import os
import json
import time
import asyncio
from datetime import datetime, timedelta
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError
import logging
from typing import Dict, Any

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ImprovedRetryConsumer:
    """
    Consumidor de reintentos mejorado con estrategias de backoff más sofisticadas
    y manejo de diferentes tipos de errores
    """
    
    def __init__(self, bootstrap_servers: str = None):
        self.bootstrap_servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        
        self.rate_limit_topic = os.getenv("KAFKA_TOPIC_RETRY_RATE_LIMIT", "retry-rate-limit")
        self.overload_topic = os.getenv("KAFKA_TOPIC_RETRY_OVERLOAD", "retry-overload")
        self.output_topic = os.getenv("KAFKA_TOPIC_NEW_QUESTIONS", "new-questions")
        
        # Configuración de reintentos
        self.max_retries = int(os.getenv("MAX_RETRY_ATTEMPTS", "3"))
        
        # Estrategias de delay por tipo de error
        self.rate_limit_base_delay = int(os.getenv("RETRY_RATE_LIMIT_DELAY", "30"))  # 30 segundos base
        self.overload_base_delay = int(os.getenv("RETRY_OVERLOAD_INITIAL_DELAY", "5"))   # 5 segundos base
        self.overload_max_delay = int(os.getenv("RETRY_OVERLOAD_MAX_DELAY", "60"))  # 60 segundos máximo
        self.overload_multiplier = float(os.getenv("RETRY_OVERLOAD_BACKOFF_FACTOR", "2.0"))  # Factor exponencial
        self.general_base_delay = 5  # 5 segundos para errores generales
        
        # Componentes
        self.consumer = None
        self.producer = None
        
        # Métricas
        self.processed_count = 0
        self.retried_count = 0
        self.discarded_count = 0
        self.start_time = time.time()
        
        self._setup_kafka()
        
        logger.info(f"Retry Consumer inicializado:")
        logger.info(f"  Max retries: {self.max_retries}")
        logger.info(f"  Rate limit delay: {self.rate_limit_base_delay}s")
        logger.info(f"  Overload delay: {self.overload_base_delay}s (x{self.overload_multiplier}, max {self.overload_max_delay}s)")
    
    def _setup_kafka(self):
        """Configura conexiones de Kafka"""
        try:
            # Consumer para múltiples tópicos de error
            self.consumer = KafkaConsumer(
                self.rate_limit_topic,
                self.overload_topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id='retry-consumer-group',
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                auto_offset_reset='earliest',
                enable_auto_commit=True,
                max_poll_records=10
            )
            
            # Producer para reenviar preguntas
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                retries=3,
                linger_ms=5
            )
            
            logger.info("✓ Conexiones Kafka establecidas")
            
        except Exception as e:
            logger.error(f"✗ Error configurando Kafka: {e}")
            raise
    
    def _calculate_delay(self, error_type: str, retry_count: int) -> int:
        """
        Calcula el delay apropiado según el tipo de error y número de reintentos
        
        Args:
            error_type: Tipo de error ('rate_limit', 'overload', 'general')
            retry_count: Número de reintentos realizados
            
        Returns:
            int: Delay en segundos
        """
        if error_type == 'rate_limit':
            # Para rate limit: delay fijo
            delay = self.rate_limit_base_delay
            
        elif error_type == 'overload':
            # Para sobrecarga: backoff exponencial con límite máximo
            delay = self.overload_base_delay * (self.overload_multiplier ** retry_count)
            delay = min(int(delay), self.overload_max_delay)
            
        else:  # general
            # Para errores generales: backoff exponencial suave
            delay = self.general_base_delay * (1.5 ** retry_count)
        
        # Limitar delay máximo a 30 minutos
        max_delay = 1800
        return min(int(delay), max_delay)
    
    def _should_retry(self, error_data: Dict[str, Any]) -> bool:
        """
        Determina si se debe reintentar una pregunta
        
        Args:
            error_data: Datos del error
            
        Returns:
            bool: True si se debe reintentar
        """
        retry_count = error_data.get('retry_count', 0)
        error_type = error_data.get('error_type', 'general')
        
        # Verificar límite máximo de reintentos
        if retry_count >= self.max_retries:
            return False
        
        # Lógica específica por tipo de error
        if error_type == 'rate_limit':
            # Rate limit: reintentar siempre hasta el máximo
            return True
        elif error_type == 'overload':
            # Sobrecarga: reintentar hasta el máximo
            return True
        else:
            # Errores generales: reintentar con menos agresividad
            return retry_count < (self.max_retries - 1)
    
    def _create_retry_message(self, error_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Crea mensaje de reintento a partir de datos de error
        
        Args:
            error_data: Datos del error original
            
        Returns:
            dict: Mensaje formateado para reintento
        """
        return {
            'question_id': error_data.get('question_id'),
            'title': error_data.get('question_title'),
            'content': error_data.get('question_content'),
            'original_best_answer': error_data.get('original_best_answer'),
            'retry_count': error_data.get('retry_count', 0) + 1,
            'previous_error': error_data.get('error_type'),
            't_ingest': error_data.get('t_ingest'),  # Preservar timestamp original
            't_retry': datetime.utcnow().isoformat()
        }
    
    def _send_retry(self, retry_message: Dict[str, Any]) -> bool:
        """Envía mensaje de reintento al tópico de preguntas"""
        try:
            future = self.producer.send(
                self.output_topic,
                key=retry_message['question_id'],
                value=retry_message
            )
            future.get(timeout=10)
            return True
        except Exception as e:
            logger.error(f"Error enviando reintento: {e}")
            return False
    
    def _process_error(self, error_data: Dict[str, Any], source_topic: str):
        """
        Procesa un error individual
        
        Args:
            error_data: Datos del error
            source_topic: Tópico de origen del error
        """
        question_id = error_data.get('question_id', 'unknown')
        error_type = error_data.get('error_type', 'general')
        retry_count = error_data.get('retry_count', 0)
        
        logger.info(f"Procesando error {error_type} para {question_id} (intento {retry_count + 1})")
        
        # Verificar si se debe reintentar
        if not self._should_retry(error_data):
            logger.warning(f"✗ Descartando {question_id} - máximo de reintentos alcanzado ({retry_count})")
            self.discarded_count += 1
            return
        
        # Calcular delay
        delay = self._calculate_delay(error_type, retry_count)
        
        logger.info(f"⏳ Esperando {delay}s antes de reintentar {question_id} (estrategia: {error_type})")
        
        # Aplicar delay
        time.sleep(delay)
        
        # Crear y enviar mensaje de reintento
        retry_message = self._create_retry_message(error_data)
        
        if self._send_retry(retry_message):
            logger.info(f"♻ Pregunta {question_id} reenviada para reintento {retry_count + 1}")
            self.retried_count += 1
        else:
            logger.error(f"✗ Error reenviando pregunta {question_id}")
    
    def _print_stats(self):
        """Imprime estadísticas del consumidor"""
        elapsed = time.time() - self.start_time
        rate = self.processed_count / elapsed if elapsed > 0 else 0
        
        logger.info(f"📊 Estadísticas Retry Consumer:")
        logger.info(f"   Procesados: {self.processed_count}")
        logger.info(f"   Reintentados: {self.retried_count}")
        logger.info(f"   Descartados: {self.discarded_count}")
        logger.info(f"   Tasa reintento: {(self.retried_count/self.processed_count*100):.1f}%" if self.processed_count > 0 else "   Tasa reintento: 0%")
        logger.info(f"   Velocidad: {rate:.2f} errores/seg")
    
    def run(self):
        """Inicia el loop principal del consumidor"""
        logger.info("🚀 Retry Consumer iniciado. Esperando errores para reintentar...")
        
        try:
            stats_counter = 0
            
            for message in self.consumer:
                error_data = message.value
                
                # Procesar error
                self._process_error(error_data, message.topic)
                self.processed_count += 1
                
                # Mostrar estadísticas cada 20 mensajes
                stats_counter += 1
                if stats_counter >= 20:
                    self._print_stats()
                    stats_counter = 0
                
        except KeyboardInterrupt:
            logger.info("⏹ Retry Consumer detenido por usuario")
        except Exception as e:
            logger.error(f"✗ Error crítico en Retry Consumer: {e}")
            raise
        finally:
            self._print_stats()
            self.close()
    
    def close(self):
        """Cierra las conexiones"""
        if self.consumer:
            self.consumer.close()
        if self.producer:
            self.producer.flush()
            self.producer.close()
        logger.info("Retry Consumer cerrado")

def main():
    """Función principal"""
    consumer = ImprovedRetryConsumer()
    consumer.run()

if __name__ == "__main__":
    main()
