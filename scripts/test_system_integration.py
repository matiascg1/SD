#!/usr/bin/env python3
"""
Script de pruebas de integración para el sistema distribuido
Verifica que todos los componentes funcionen correctamente
"""

import os
import sys
import time
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any

# Agregar src al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from kafka import KafkaProducer, KafkaConsumer
from kafka.errors import KafkaError
import redis

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SystemIntegrationTester:
    """
    Tester de integración del sistema completo
    """
    
    def __init__(self):
        self.kafka_bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        self.redis_host = os.getenv("CACHE_HOST", "redis")
        self.redis_port = int(os.getenv("CACHE_PORT", "6379"))
        
        # Tópicos a verificar
        self.topics = [
            "questions-pending",
            "llm-responses-success",
            "llm-errors-rate-limit",
            "llm-errors-overload",
            "llm-errors-general",
            "responses-validated"
        ]
        
        self.test_results = {}
        
    def test_kafka_connectivity(self) -> bool:
        """Prueba conectividad con Kafka"""
        logger.info("🔍 Probando conectividad con Kafka...")
        
        try:
            producer = KafkaProducer(
                bootstrap_servers=self.kafka_bootstrap,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                request_timeout_ms=5000
            )
            
            # Enviar mensaje de prueba
            test_message = {
                "test": True,
                "timestamp": datetime.utcnow().isoformat(),
                "message": "Integration test message"
            }
            
            future = producer.send("test-topic", test_message)
            producer.flush(timeout=5)
            
            producer.close()
            
            logger.info("✅ Kafka conectividad: OK")
            return True
            
        except Exception as e:
            logger.error(f"❌ Kafka conectividad: FAILED - {e}")
            return False
    
    def test_redis_connectivity(self) -> bool:
        """Prueba conectividad con Redis"""
        logger.info("🔍 Probando conectividad con Redis...")
        
        try:
            r = redis.Redis(host=self.redis_host, port=self.redis_port, db=0)
            
            # Test básico
            r.set("test_key", "test_value", ex=60)
            value = r.get("test_key")
            
            if value and value.decode() == "test_value":
                r.delete("test_key")
                logger.info("✅ Redis conectividad: OK")
                return True
            else:
                logger.error("❌ Redis conectividad: FAILED - valor no coincide")
                return False
                
        except Exception as e:
            logger.error(f"❌ Redis conectividad: FAILED - {e}")
            return False
    
    def test_topic_creation(self) -> bool:
        """Verifica que los tópicos necesarios existan o puedan crearse"""
        logger.info("🔍 Verificando tópicos de Kafka...")
        
        try:
            from kafka.admin import KafkaAdminClient, NewTopic
            
            admin_client = KafkaAdminClient(
                bootstrap_servers=self.kafka_bootstrap,
                request_timeout_ms=5000
            )
            
            # Obtener tópicos existentes
            existing_topics = admin_client.list_topics()
            
            missing_topics = []
            for topic in self.topics:
                if topic not in existing_topics:
                    missing_topics.append(topic)
            
            if missing_topics:
                logger.info(f"Creando tópicos faltantes: {missing_topics}")
                
                new_topics = [
                    NewTopic(name=topic, num_partitions=1, replication_factor=1)
                    for topic in missing_topics
                ]
                
                admin_client.create_topics(new_topics, validate_only=False)
                time.sleep(2)  # Esperar a que se creen
            
            admin_client.close()
            logger.info("✅ Tópicos de Kafka: OK")
            return True
            
        except Exception as e:
            logger.error(f"❌ Tópicos de Kafka: FAILED - {e}")
            return False
    
    def test_llm_connector(self) -> bool:
        """Prueba el conector LLM"""
        logger.info("🔍 Probando conector LLM...")
        
        try:
            from improved_llm_connector import ImprovedLLMConnector
            
            connector = ImprovedLLMConnector()
            
            # Test con pregunta simple
            answer = connector.generate_answer(
                "What is 2+2?",
                "Simple math question for testing"
            )
            
            if answer and len(answer) > 0:
                logger.info(f"✅ LLM Connector: OK - Respuesta: {answer[:50]}...")
                return True
            else:
                logger.error("❌ LLM Connector: FAILED - respuesta vacía")
                return False
                
        except Exception as e:
            logger.error(f"❌ LLM Connector: FAILED - {e}")
            return False
    
    def test_score_calculator(self) -> bool:
        """Prueba el calculador de scores"""
        logger.info("🔍 Probando calculador de scores...")
        
        try:
            from score_calculator import ScoreCalculator
            
            calculator = ScoreCalculator()
            
            # Test con textos similares
            score1 = calculator.calculate_score(
                "Paris is the capital of France",
                "The capital of France is Paris"
            )
            
            # Test con textos diferentes
            score2 = calculator.calculate_score(
                "Paris is the capital of France",
                "The sun is a star"
            )
            
            if score1 > score2 and score1 > 0.5:
                logger.info(f"✅ Score Calculator: OK - Score similar: {score1:.3f}, Score diferente: {score2:.3f}")
                return True
            else:
                logger.error(f"❌ Score Calculator: FAILED - Scores incorrectos: {score1:.3f}, {score2:.3f}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Score Calculator: FAILED - {e}")
            return False
    
    def test_data_store(self) -> bool:
        """Prueba el almacén de datos"""
        logger.info("🔍 Probando almacén de datos...")
        
        try:
            from data_store import DataStore
            
            # Usar base de datos de prueba
            test_db_path = "data/test_integration.db"
            store = DataStore(test_db_path)
            
            # Test de inserción
            test_data = {
                "question_id": "test_q1",
                "attempt_no": 0,
                "question_title": "Test Question",
                "question_content": "This is a test",
                "original_best_answer": "Test answer",
                "llm_generated_answer": "Generated test answer",
                "quality_score": 0.85,
                "decision": "accept",
                "prev_error": None,
                "t_ingest": datetime.utcnow().isoformat(),
                "t_llm_end": datetime.utcnow().isoformat(),
                "t_quality_end": datetime.utcnow().isoformat(),
                "lat_llm_ms": 1500.0,
                "lat_quality_ms": 200.0,
                "lat_e2e_ms": 1700.0
            }
            
            store.upsert_result(test_data)
            store.close()
            
            # Limpiar archivo de prueba
            if os.path.exists(test_db_path):
                os.remove(test_db_path)
            
            logger.info("✅ Data Store: OK")
            return True
            
        except Exception as e:
            logger.error(f"❌ Data Store: FAILED - {e}")
            return False
    
    def test_end_to_end_flow(self) -> bool:
        """Prueba el flujo completo end-to-end (simplificado)"""
        logger.info("🔍 Probando flujo end-to-end...")
        
        try:
            # Enviar pregunta de prueba
            producer = KafkaProducer(
                bootstrap_servers=self.kafka_bootstrap,
                value_serializer=lambda v: json.dumps(v).encode('utf-8')
            )
            
            test_question = {
                "question_id": f"e2e_test_{int(time.time())}",
                "title": "Integration Test Question",
                "content": "This is an end-to-end integration test",
                "original_best_answer": "This is the expected answer",
                "retry_count": 0,
                "previous_error": None,
                "t_ingest": datetime.utcnow().isoformat()
            }
            
            producer.send("questions-pending", test_question)
            producer.flush()
            producer.close()
            
            logger.info("✅ End-to-End Flow: OK - Pregunta enviada")
            logger.info("   Nota: Verificar manualmente que la pregunta sea procesada por los consumidores")
            return True
            
        except Exception as e:
            logger.error(f"❌ End-to-End Flow: FAILED - {e}")
            return False
    
    def run_all_tests(self) -> Dict[str, bool]:
        """Ejecuta todas las pruebas"""
        logger.info("=" * 60)
        logger.info("🚀 INICIANDO PRUEBAS DE INTEGRACIÓN DEL SISTEMA")
        logger.info("=" * 60)
        
        tests = [
            ("Kafka Connectivity", self.test_kafka_connectivity),
            ("Redis Connectivity", self.test_redis_connectivity),
            ("Topic Creation", self.test_topic_creation),
            ("LLM Connector", self.test_llm_connector),
            ("Score Calculator", self.test_score_calculator),
            ("Data Store", self.test_data_store),
            ("End-to-End Flow", self.test_end_to_end_flow)
        ]
        
        results = {}
        passed = 0
        total = len(tests)
        
        for test_name, test_func in tests:
            try:
                result = test_func()
                results[test_name] = result
                if result:
                    passed += 1
            except Exception as e:
                logger.error(f"❌ {test_name}: ERROR - {e}")
                results[test_name] = False
        
        # Resumen
        logger.info("=" * 60)
        logger.info("📊 RESUMEN DE PRUEBAS")
        logger.info("=" * 60)
        
        for test_name, result in results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{test_name}: {status}")
        
        logger.info(f"\nTotal: {passed}/{total} pruebas pasaron")
        
        if passed == total:
            logger.info("🎉 ¡TODAS LAS PRUEBAS PASARON! El sistema está listo.")
        else:
            logger.warning(f"⚠️  {total - passed} pruebas fallaron. Revisar configuración.")
        
        return results

def main():
    """Función principal"""
    tester = SystemIntegrationTester()
    results = tester.run_all_tests()
    
    # Código de salida
    all_passed = all(results.values())
    sys.exit(0 if all_passed else 1)

if __name__ == "__main__":
    main()