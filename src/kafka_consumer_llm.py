import os
import json
import time
from datetime import datetime
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError
import logging

from src.llm_connector import ImprovedLLMConnector, RateLimitError, OverloadError, LLMError

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ImprovedLLMConsumer:
    def __init__(self, bootstrap_servers: str = None):
        self.bootstrap_servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        
        self.source_topic = os.getenv("KAFKA_TOPIC_NEW_QUESTIONS", "new-questions")
        self.success_topic = os.getenv("KAFKA_TOPIC_LLM_RESPONSES", "llm-responses")
        self.error_rate_limit_topic = os.getenv("KAFKA_TOPIC_RETRY_RATE_LIMIT", "retry-rate-limit")
        self.error_overload_topic = os.getenv("KAFKA_TOPIC_RETRY_OVERLOAD", "retry-overload")
        self.error_general_topic = os.getenv("KAFKA_TOPIC_RETRY_OVERLOAD", "retry-overload")
        
        self.llm_connector = ImprovedLLMConnector()
        self.consumer = None
        self.producer = None
        
        self.processed_count = 0
        self.success_count = 0
        self.error_count = 0
        self.start_time = time.time()
        
        logger.info(f"LLM Consumer inicializado")
        logger.info(f"  Source topic: {self.source_topic}")
        logger.info(f"  Success topic: {self.success_topic}")
    
    def _setup_kafka(self):
        try:
            self.consumer = KafkaConsumer(
                self.source_topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id='llm-consumer-group',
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
                retries=3,
                linger_ms=5
            )
            
            logger.info("✓ Conexiones Kafka establecidas")
            
        except Exception as e:
            logger.error(f"✗ Error configurando Kafka: {e}")
            raise
    
    def _send_to_topic(self, topic: str, message: dict, key: str = None) -> bool:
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
    
    def _process_question(self, question_data: dict) -> bool:
        question_id = question_data.get('question_id', 'unknown')
        question_title = question_data.get('title', '')
        question_content = question_data.get('content', '')
        
        logger.info(f"Procesando pregunta: {question_id}")
        
        try:
            llm_answer = self.llm_connector.generate_answer(question_title, question_content)
            
            success_message = {
                "question_id": question_id,
                "question_title": question_title,
                "question_content": question_content,
                "original_best_answer": question_data.get('original_best_answer', ''),
                "llm_generated_answer": llm_answer,
                "retry_count": question_data.get('retry_count', 0),
                "previous_error": question_data.get('previous_error'),
                "t_ingest": question_data.get('t_ingest'),
                "t_llm_start": datetime.utcnow().isoformat(),
                "t_llm_end": datetime.utcnow().isoformat()
            }
            
            if self._send_to_topic(self.success_topic, success_message):
                logger.info(f"✓ Pregunta {question_id} procesada exitosamente")
                self.success_count += 1
                return True
            else:
                logger.error(f"✗ Error enviando respuesta exitosa para {question_id}")
                return False
                
        except RateLimitError as e:
            logger.warning(f"⚠ Rate limit error para {question_id}: {e}")
            return self._handle_error(question_data, 'rate_limit', str(e), self.error_rate_limit_topic)
            
        except OverloadError as e:
            logger.warning(f"⚠ Overload error para {question_id}: {e}")
            return self._handle_error(question_data, 'overload', str(e), self.error_overload_topic)
            
        except LLMError as e:
            logger.warning(f"⚠ LLM error para {question_id}: {e}")
            return self._handle_error(question_data, e.error_type, str(e), self.error_general_topic)
            
        except Exception as e:
            logger.error(f"✗ Error inesperado procesando {question_id}: {e}")
            return self._handle_error(question_data, 'general', str(e), self.error_general_topic)
    
    def _handle_error(self, question_data: dict, error_type: str, error_message: str, error_topic: str) -> bool:
        error_message_data = {
            "question_id": question_data.get('question_id'),
            "question_title": question_data.get('title'),
            "question_content": question_data.get('content'),
            "original_best_answer": question_data.get('original_best_answer'),
            "retry_count": question_data.get('retry_count', 0),
            "error_type": error_type,
            "error_message": error_message,
            "previous_error": question_data.get('previous_error'),
            "t_ingest": question_data.get('t_ingest'),
            "t_error": datetime.utcnow().isoformat()
        }
        
        if self._send_to_topic(error_topic, error_message_data):
            logger.info(f"✓ Error {error_type} enviado a {error_topic}")
            self.error_count += 1
            return True
        else:
            logger.error(f"✗ Error enviando error {error_type} a {error_topic}")
            return False
    
    def _print_stats(self):
        elapsed = time.time() - self.start_time
        rate = self.processed_count / elapsed if elapsed > 0 else 0
        
        logger.info(f"📊 Estadísticas LLM Consumer:")
        logger.info(f"   Procesadas: {self.processed_count}")
        logger.info(f"   Exitosas: {self.success_count}")
        logger.info(f"   Errores: {self.error_count}")
        logger.info(f"   Tasa éxito: {(self.success_count/self.processed_count*100):.1f}%" if self.processed_count > 0 else "   Tasa éxito: 0%")
        logger.info(f"   Velocidad: {rate:.2f} preguntas/seg")
    
    def run(self):
        logger.info("🚀 LLM Consumer iniciado. Esperando conexión a Kafka...")
        
        time.sleep(15)
        
        self._setup_kafka()
        
        logger.info("✓ Conectado a Kafka, comenzando a consumir mensajes...")
        logger.info(f"📥 Escuchando tópico: {self.source_topic}")
        
        try:
            stats_counter = 0
            empty_polls = 0
            
            while True:
                messages = self.consumer.poll(timeout_ms=2000, max_records=10)
                
                if not messages:
                    empty_polls += 1
                    if empty_polls % 30 == 0:
                        logger.info(f"⏳ Esperando mensajes... ({empty_polls} polls vacíos)")
                    continue
                
                empty_polls = 0
                
                for topic_partition, records in messages.items():
                    logger.info(f"📨 Recibidos {len(records)} mensajes de {topic_partition}")
                    
                    for message in records:
                        question_data = message.value
                        
                        self._process_question(question_data)
                        self.processed_count += 1
                        
                        stats_counter += 1
                        if stats_counter >= 10:
                            self._print_stats()
                            stats_counter = 0
                
        except KeyboardInterrupt:
            logger.info("⏹ LLM Consumer detenido por usuario")
        except Exception as e:
            logger.error(f"✗ Error crítico en LLM Consumer: {e}")
            import traceback
            traceback.print_exc()
            raise
        finally:
            self._print_stats()
            self.close()
    
    def close(self):
        if self.consumer:
            self.consumer.close()
        if self.producer:
            self.producer.flush()
            self.producer.close()
        logger.info("LLM Consumer cerrado")

def main():
    consumer = ImprovedLLMConsumer()
    consumer.run()

if __name__ == "__main__":
    main()
