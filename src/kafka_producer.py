import json
from kafka import KafkaProducer
from kafka.errors import KafkaError
import logging
from typing import Dict, Any
from config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class QuestionProducer:
    """Producer para enviar preguntas a Kafka"""
    
    def __init__(self, bootstrap_servers='kafka:9092'):
        self.bootstrap_servers = bootstrap_servers
        self.producer = None
        self._connect()
    
    def _connect(self):
        """Establece conexión con Kafka"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',  # Esperar confirmación de todos los replicas
                retries=3,
                max_in_flight_requests_per_connection=1  # Garantizar orden
            )
            logger.info(f"✓ Kafka Producer conectado a {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"✗ Error conectando Kafka Producer: {e}")
            raise
    
    def send_question(self, topic: str, question: Dict[str, Any], retry_count: int = 0):
        """
        Envía una pregunta al tópico especificado
        
        Args:
            topic: Nombre del tópico de Kafka
            question: Diccionario con los datos de la pregunta
            retry_count: Número de reintentos realizados
        """
        try:
            question['retry_count'] = retry_count
            
            future = self.producer.send(
                topic,
                key=question.get('question_id'),
                value=question
            )
            
            # Esperar confirmación
            record_metadata = future.get(timeout=10)
            
            logger.info(
                f"✓ Pregunta enviada a {topic}: {question.get('question_id')} "
                f"(partition: {record_metadata.partition}, offset: {record_metadata.offset})"
            )
            return True
            
        except KafkaError as e:
            logger.error(f"✗ Error enviando pregunta a Kafka: {e}")
            return False
    
    def close(self):
        """Cierra la conexión del producer"""
        if self.producer:
            self.producer.flush()
            self.producer.close()
            logger.info("Kafka Producer cerrado")


class ResponseProducer:
    """Producer para enviar respuestas del LLM a Kafka"""
    
    def __init__(self, bootstrap_servers='kafka:9092'):
        self.bootstrap_servers = bootstrap_servers
        self.producer = None
        self._connect()
    
    def _connect(self):
        """Establece conexión con Kafka"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                retries=3
            )
            logger.info(f"✓ Response Producer conectado a {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"✗ Error conectando Response Producer: {e}")
            raise
    
    def send_response(self, topic: str, response: Dict[str, Any]):
        """Envía una respuesta al tópico especificado"""
        try:
            future = self.producer.send(
                topic,
                key=response.get('question_id'),
                value=response
            )
            
            record_metadata = future.get(timeout=10)
            logger.info(
                f"✓ Respuesta enviada a {topic}: {response.get('question_id')} "
                f"(partition: {record_metadata.partition})"
            )
            return True
            
        except KafkaError as e:
            logger.error(f"✗ Error enviando respuesta: {e}")
            return False
    
    def close(self):
        """Cierra la conexión del producer"""
        if self.producer:
            self.producer.flush()
            self.producer.close()
            logger.info("Response Producer cerrado")
