import os
import csv
import asyncio
import json
import time
import random
from datetime import datetime
from typing import List, Dict, Any
from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError
import redis.asyncio as redis
import logging

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ImprovedAsyncTrafficGenerator:
    """
    Generador de tráfico asíncrono mejorado con integración de caché Redis
    y verificación de preguntas ya procesadas
    """
    
    def __init__(self):
        # Configuración Kafka
        self.bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        self.target_topic = os.getenv("KAFKA_TOPIC_NEW_QUESTIONS", "new-questions")
        
        # Configuración Redis
        self.redis_host = os.getenv("CACHE_HOST", "redis")
        self.redis_port = int(os.getenv("CACHE_PORT", "6379"))
        self.redis_db = int(os.getenv("CACHE_DB", "0"))
        
        # Configuración del dataset
        self.csv_path = os.getenv("DATA_PATH", "data/test.csv")
        
        # Configuración de tráfico
        self.throttle_ms = int(os.getenv("THROTTLE_MS", "100"))  # Pausa entre mensajes
        self.max_questions = int(os.getenv("TRAFFIC_NUM_REQUESTS", "1000"))
        
        # Componentes
        self.producer = None
        self.redis_client = None
        
        # Métricas
        self.sent_count = 0
        self.cached_count = 0
        self.error_count = 0
        self.start_time = None
        
        logger.info(f"Traffic Generator inicializado:")
        logger.info(f"  Dataset: {self.csv_path}")
        logger.info(f"  Target topic: {self.target_topic}")
        logger.info(f"  Max questions: {self.max_questions}")
        logger.info(f"  Throttle: {self.throttle_ms}ms")
    
    async def _setup_connections(self):
        """Configura conexiones a Kafka y Redis"""
        try:
            # Kafka Producer
            self.producer = AIOKafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                linger_ms=10,
                max_request_size=1024*1024
            )
            await self.producer.start()
            
            # Redis Client
            self.redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                db=self.redis_db,
                decode_responses=True
            )
            
            # Test Redis connection
            await self.redis_client.ping()
            
            logger.info("✓ Conexiones establecidas (Kafka + Redis)")
            
        except Exception as e:
            logger.error(f"✗ Error configurando conexiones: {e}")
            raise
    
    async def _check_cache(self, question_id: str) -> bool:
        """
        Verifica si una pregunta ya está en caché
        
        Returns:
            bool: True si está en caché, False si no
        """
        try:
            cache_key = f"question:{question_id}"
            result = await self.redis_client.get(cache_key)
            return result is not None
        except Exception as e:
            logger.warning(f"Error verificando caché para {question_id}: {e}")
            return False
    
    async def _load_questions(self) -> List[Dict[str, Any]]:
        """Carga preguntas desde el archivo CSV"""
        questions = []
        
        try:
            with open(self.csv_path, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                
                for i, row in enumerate(reader):
                    if len(row) < 4:
                        continue
                    
                    # Formato: [class_index, title, content, best_answer]
                    question = {
                        "question_id": f"q-{i}",
                        "class_index": row[0],
                        "title": row[1],
                        "content": row[2],
                        "original_best_answer": row[3],
                        "retry_count": 0,
                        "previous_error": None
                    }
                    
                    questions.append(question)
                    
                    if len(questions) >= self.max_questions:
                        break
            
            logger.info(f"✓ Cargadas {len(questions)} preguntas desde {self.csv_path}")
            return questions
            
        except Exception as e:
            logger.error(f"✗ Error cargando preguntas: {e}")
            raise
    
    async def _send_question(self, question: Dict[str, Any]) -> bool:
        """Envía una pregunta a Kafka"""
        try:
            # Agregar timestamp de ingreso
            question['t_ingest'] = datetime.utcnow().isoformat()
            
            # Enviar a Kafka
            await self.producer.send_and_wait(
                self.target_topic,
                key=question['question_id'],
                value=question
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Error enviando pregunta {question['question_id']}: {e}")
            return False
    
    async def _process_questions(self, questions: List[Dict[str, Any]]):
        """Procesa la lista de preguntas"""
        logger.info(f"🚀 Iniciando procesamiento de {len(questions)} preguntas...")
        
        for i, question in enumerate(questions):
            question_id = question['question_id']
            
            # Verificar caché
            is_cached = await self._check_cache(question_id)
            
            if is_cached:
                logger.debug(f"⚡ Pregunta {question_id} ya en caché, saltando...")
                self.cached_count += 1
            else:
                # Enviar pregunta
                success = await self._send_question(question)
                
                if success:
                    logger.debug(f"✓ Pregunta {question_id} enviada")
                    self.sent_count += 1
                else:
                    logger.error(f"✗ Error enviando pregunta {question_id}")
                    self.error_count += 1
            
            # Throttling
            if self.throttle_ms > 0:
                await asyncio.sleep(self.throttle_ms / 1000.0)
            
            # Estadísticas cada 100 preguntas
            if (i + 1) % 100 == 0:
                await self._print_stats()
    
    async def _print_stats(self):
        """Imprime estadísticas del generador"""
        if self.start_time:
            elapsed = time.time() - self.start_time
            rate = self.sent_count / elapsed if elapsed > 0 else 0
            
            logger.info(f"📊 Estadísticas Traffic Generator:")
            logger.info(f"   Enviadas: {self.sent_count}")
            logger.info(f"   En caché: {self.cached_count}")
            logger.info(f"   Errores: {self.error_count}")
            logger.info(f"   Velocidad: {rate:.2f} preguntas/seg")
    
    async def run(self):
        """Ejecuta el generador de tráfico"""
        self.start_time = time.time()
        
        try:
            # Configurar conexiones
            await self._setup_connections()
            
            # Cargar preguntas
            questions = await self._load_questions()
            
            if not questions:
                logger.error("No se encontraron preguntas para procesar")
                return
            
            # Procesar preguntas
            await self._process_questions(questions)
            
            # Estadísticas finales
            await self._print_stats()
            
            logger.info("✅ Generación de tráfico completada")
            
        except Exception as e:
            logger.error(f"✗ Error en generador de tráfico: {e}")
            raise
        finally:
            await self._cleanup()
    
    async def _cleanup(self):
        """Limpia recursos"""
        if self.producer:
            await self.producer.stop()
        if self.redis_client:
            await self.redis_client.close()
        logger.info("Recursos liberados")

async def main():
    """Función principal"""
    generator = ImprovedAsyncTrafficGenerator()
    await generator.run()

if __name__ == "__main__":
    asyncio.run(main())
