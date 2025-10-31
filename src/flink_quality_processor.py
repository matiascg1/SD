import os
import json
from datetime import datetime
from typing import Dict, Any, Optional
import logging
import time

from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError

from src.score_calculator import ScoreCalculator

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración desde variables de entorno
QUALITY_THRESHOLD = float(os.getenv('QUALITY_SCORE_THRESHOLD', '0.6'))
MAX_RETRY_ATTEMPTS = int(os.getenv('MAX_RETRY_ATTEMPTS', '3'))
BOOTSTRAP_SERVERS = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'kafka:9092')

# Tópicos
INPUT_TOPIC = os.getenv('KAFKA_TOPIC_LLM_RESPONSES', 'llm-responses')
OUTPUT_VALID_TOPIC = os.getenv('KAFKA_TOPIC_VALIDATED_RESULTS', 'validated-results')
OUTPUT_REGEN_TOPIC = os.getenv('KAFKA_TOPIC_NEW_QUESTIONS', 'new-questions')

# Inicializar calculadora de score
scorer = ScoreCalculator()

def _to_json(data: Dict[str, Any]) -> str:
    """Convierte diccionario a JSON string"""
    return json.dumps(data, ensure_ascii=False)

class SimpleQualityProcessor:
    """
    Procesador de calidad simplificado usando Kafka directamente
    Alternativa a PyFlink cuando no está disponible
    """
    
    def __init__(self):
        self.bootstrap_servers = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'kafka:9092')
        self.input_topic = os.getenv('KAFKA_TOPIC_LLM_RESPONSES', 'llm-responses')
        self.output_valid_topic = os.getenv('KAFKA_TOPIC_VALIDATED_RESULTS', 'validated-results')
        self.output_regen_topic = os.getenv('KAFKA_TOPIC_NEW_QUESTIONS', 'new-questions')
        
        self.quality_threshold = float(os.getenv('QUALITY_SCORE_THRESHOLD', '0.3'))
        self.max_retry_attempts = int(os.getenv('MAX_RETRY_ATTEMPTS', '3'))
        
        self.scorer = ScoreCalculator()
        self.attempts_tracker = {}  # Rastrear intentos por pregunta
        
        # Métricas
        self.processed_count = 0
        self.accepted_count = 0
        self.regenerated_count = 0
        self.rejected_count = 0
        
        logger.info("Quality Processor inicializado")
        logger.info(f"  Input topic: {self.input_topic}")
        logger.info(f"  Output valid topic: {self.output_valid_topic}")
        logger.info(f"  Output regen topic: {self.output_regen_topic}")
        logger.info(f"  Quality threshold: {self.quality_threshold}")
        logger.info(f"  Max retry attempts: {self.max_retry_attempts}")
    
    def _setup_kafka(self):
        """Configura conexiones de Kafka"""
        try:
            self.consumer = KafkaConsumer(
                self.input_topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id='quality-processor-group',
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                auto_offset_reset='earliest',
                enable_auto_commit=True,
                max_poll_records=10,
                max_poll_interval_ms=600000,  # 10 minutos
                session_timeout_ms=60000,  # 1 minuto
                heartbeat_interval_ms=20000,  # 20 segundos
                fetch_min_bytes=1,
                fetch_max_wait_ms=500
            )
            
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                retries=3
            )
            
            logger.info("✓ Conexiones Kafka establecidas")
            
        except Exception as e:
            logger.error(f"✗ Error configurando Kafka: {e}")
            raise
    
    def _send_to_topic(self, topic: str, message: dict, key: str = None) -> bool:
        """Envía mensaje a un tópico"""
        try:
            future = self.producer.send(
                topic,
                key=key or message.get('question_id'),
                value=message
            )
            future.get(timeout=10)
            return True
        except Exception as e:
            logger.error(f"Error enviando mensaje a {topic}: {e}")
            return False
    
    def _process_response(self, response_data: dict):
        """Procesa una respuesta del LLM"""
        question_id = response_data.get('question_id', 'unknown')
        
        try:
            # Agregar timestamp de inicio de procesamiento de calidad
            response_data['t_quality_start'] = datetime.utcnow().isoformat()
            
            # Calcular score de calidad
            original_answer = response_data.get('original_best_answer', '')
            llm_answer = response_data.get('llm_generated_answer', '')
            
            quality_score = self.scorer.calculate_score(original_answer, llm_answer)
            response_data['quality_score'] = float(quality_score)
            
            # Obtener intentos actuales
            current_attempts = self.attempts_tracker.get(question_id, 0)
            if current_attempts == 0:
                current_attempts = int(response_data.get('retry_count', 0))
            
            logger.info(f"Procesando {question_id}: score={quality_score:.4f}, attempts={current_attempts}")
            
            # Decidir si aceptar o regenerar
            if quality_score >= self.quality_threshold:
                # Calidad suficiente - aceptar
                response_data['decision'] = 'accept'
                response_data['t_quality_end'] = datetime.utcnow().isoformat()
                
                # Limpiar rastreador
                if question_id in self.attempts_tracker:
                    del self.attempts_tracker[question_id]
                
                # Enviar a tópico de respuestas validadas
                if self._send_to_topic(self.output_valid_topic, response_data):
                    logger.info(f"✓ {question_id} aceptado (score: {quality_score:.4f})")
                    self.accepted_count += 1
                
            else:
                # Calidad insuficiente - verificar si se puede regenerar
                if current_attempts + 1 >= self.max_retry_attempts:
                    # Máximo de intentos alcanzado - aceptar con flag
                    response_data['decision'] = 'reject_max_attempts'
                    response_data['t_quality_end'] = datetime.utcnow().isoformat()
                    response_data['retry_count'] = current_attempts + 1
                    
                    # Limpiar rastreador
                    if question_id in self.attempts_tracker:
                        del self.attempts_tracker[question_id]
                    
                    # Enviar a tópico de respuestas validadas (para métricas)
                    if self._send_to_topic(self.output_valid_topic, response_data):
                        logger.warning(f"⚠ {question_id} rechazado - máximo intentos (score: {quality_score:.4f})")
                        self.rejected_count += 1
                    
                else:
                    # Regenerar - enviar de vuelta a cola de preguntas
                    new_attempts = current_attempts + 1
                    self.attempts_tracker[question_id] = new_attempts
                    
                    # Crear mensaje de regeneración
                    regen_message = {
                        'question_id': response_data.get('question_id'),
                        'title': response_data.get('question_title'),
                        'content': response_data.get('question_content'),
                        'original_best_answer': response_data.get('original_best_answer'),
                        'retry_count': new_attempts,
                        'previous_error': 'low_quality',
                        't_ingest': response_data.get('t_ingest'),
                        't_quality_feedback': datetime.utcnow().isoformat()
                    }
                    
                    # Enviar a tópico de regeneración
                    if self._send_to_topic(self.output_regen_topic, regen_message):
                        logger.info(f"♻ {question_id} enviado para regeneración (score: {quality_score:.4f}, intento: {new_attempts})")
                        self.regenerated_count += 1
            
            self.processed_count += 1
            
        except Exception as e:
            logger.error(f"Error procesando {question_id}: {e}")
            # En caso de error, enviar respuesta como aceptada para no perderla
            try:
                response_data['decision'] = 'error_processing'
                response_data['error_message'] = str(e)
                response_data['t_quality_end'] = datetime.utcnow().isoformat()
                self._send_to_topic(self.output_valid_topic, response_data)
            except:
                pass
    
    def _print_stats(self):
        """Imprime estadísticas del procesador"""
        logger.info(f"📊 Estadísticas Quality Processor:")
        logger.info(f"   Procesadas: {self.processed_count}")
        logger.info(f"   Aceptadas: {self.accepted_count}")
        logger.info(f"   Regeneradas: {self.regenerated_count}")
        logger.info(f"   Rechazadas: {self.rejected_count}")
        if self.processed_count > 0:
            accept_rate = (self.accepted_count / self.processed_count) * 100
            logger.info(f"   Tasa aceptación: {accept_rate:.1f}%")
    
    def run(self):
        """Inicia el loop principal del procesador"""
        logger.info("Quality Processor iniciado. Esperando conexión a Kafka...")
        
        time.sleep(15)
        
        self._setup_kafka()
        
        logger.info("✓ Conectado a Kafka, comenzando a consumir mensajes...")
        logger.info(f"📥 Escuchando tópico: {self.input_topic}")
        
        try:
            stats_counter = 0
            empty_polls = 0
            
            while True:
                messages = self.consumer.poll(timeout_ms=2000, max_records=10)
                
                if not messages:
                    empty_polls += 1
                    if empty_polls % 30 == 0:  # Cada minuto
                        logger.info(f"⏳ Esperando mensajes... ({empty_polls} polls vacíos)")
                    continue
                
                # Reset contador de polls vacíos
                empty_polls = 0
                
                for topic_partition, records in messages.items():
                    logger.info(f"📨 Recibidos {len(records)} mensajes de {topic_partition}")
                    
                    for message in records:
                        response_data = message.value
                        
                        self._process_response(response_data)
                        
                        stats_counter += 1
                        if stats_counter >= 10:
                            self._print_stats()
                            stats_counter = 0
                
        except KeyboardInterrupt:
            logger.info("⏹ Quality Processor detenido por usuario")
        except Exception as e:
            logger.error(f"✗ Error crítico en Quality Processor: {e}")
            import traceback
            traceback.print_exc()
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
        logger.info("Quality Processor cerrado")

def main():
    """Función principal del procesador de calidad"""
    logger.info("=== Iniciando Quality Processor ===")
    
    try:
        processor = SimpleQualityProcessor()
        processor.run()
        
    except Exception as e:
        logger.error(f"Error ejecutando Quality Processor: {e}")
        raise

if __name__ == "__main__":
    main()
