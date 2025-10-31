import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from kafka import KafkaConsumer, KafkaAdminClient
from kafka.admin import ConfigResource, ConfigResourceType
import redis
from src.data_store import DataStore
import time
from datetime import datetime
import json

def get_kafka_metrics():
    """Obtiene métricas de Kafka"""
    try:
        admin_client = KafkaAdminClient(
            bootstrap_servers='kafka:9092',
            client_id='monitor'
        )
        
        topics = [
            'questions-pending',
            'llm-responses-success',
            'llm-errors-rate-limit',
            'llm-errors-overload',
            'responses-validated'
        ]
        
        metrics = {}
        for topic in topics:
            try:
                consumer = KafkaConsumer(
                    topic,
                    bootstrap_servers='kafka:9092',
                    auto_offset_reset='earliest',
                    enable_auto_commit=False,
                    consumer_timeout_ms=1000
                )
                
                # Obtener particiones
                partitions = consumer.partitions_for_topic(topic)
                if partitions:
                    # Contar mensajes aproximados
                    end_offsets = consumer.end_offsets([
                        (topic, p) for p in partitions
                    ])
                    total_messages = sum(end_offsets.values())
                    metrics[topic] = total_messages
                else:
                    metrics[topic] = 0
                
                consumer.close()
            except Exception as e:
                metrics[topic] = f"Error: {str(e)}"
        
        return metrics
    except Exception as e:
        return {"error": str(e)}

def get_redis_metrics():
    """Obtiene métricas de Redis"""
    try:
        r = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        info = r.info()
        
        return {
            'connected_clients': info.get('connected_clients', 0),
            'used_memory_human': info.get('used_memory_human', 'N/A'),
            'total_keys': r.dbsize(),
            'hits': info.get('keyspace_hits', 0),
            'misses': info.get('keyspace_misses', 0),
            'hit_rate': (info.get('keyspace_hits', 0) / 
                        (info.get('keyspace_hits', 0) + info.get('keyspace_misses', 1))) * 100
        }
    except Exception as e:
        return {"error": str(e)}

def get_database_metrics():
    """Obtiene métricas de la base de datos"""
    try:
        store = DataStore()
        df = store.get_all_results()
        
        if df.empty:
            return {
                'total_questions': 0,
                'avg_score': 0,
                'regeneration_rate': 0
            }
        
        return {
            'total_questions': len(df),
            'total_requests': int(df['request_count'].sum()),
            'avg_score': float(df['quality_score'].mean()) if not df['quality_score'].isna().all() else 0,
            'regeneration_rate': float((df['request_count'] > 1).sum() / len(df) * 100)
        }
    except Exception as e:
        return {"error": str(e)}

def clear_screen():
    """Limpia la pantalla"""
    os.system('cls' if os.name == 'nt' else 'clear')

def monitor_loop():
    """Loop principal de monitoreo"""
    print("🚀 Iniciando monitoreo del sistema...")
    print("   Presiona Ctrl+C para detener\n")
    time.sleep(2)
    
    try:
        while True:
            clear_screen()
            
            print("=" * 80)
            print(f"MONITOREO DEL SISTEMA - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("=" * 80)
            print()
            
            # Métricas de Kafka
            print("📨 KAFKA - Mensajes en Tópicos")
            print("-" * 80)
            kafka_metrics = get_kafka_metrics()
            if 'error' in kafka_metrics:
                print(f"❌ Error: {kafka_metrics['error']}")
            else:
                for topic, count in kafka_metrics.items():
                    topic_short = topic.replace('llm-', '').replace('responses-', '')
                    print(f"  {topic_short:30s}: {count:>6}")
            print()
            
            # Métricas de Redis
            print("💾 REDIS - Caché")
            print("-" * 80)
            redis_metrics = get_redis_metrics()
            if 'error' in redis_metrics:
                print(f"❌ Error: {redis_metrics['error']}")
            else:
                print(f"  Clientes conectados: {redis_metrics['connected_clients']}")
                print(f"  Memoria usada: {redis_metrics['used_memory_human']}")
                print(f"  Total de keys: {redis_metrics['total_keys']}")
                print(f"  Cache hits: {redis_metrics['hits']}")
                print(f"  Cache misses: {redis_metrics['misses']}")
                print(f"  Hit rate: {redis_metrics['hit_rate']:.2f}%")
            print()
            
            # Métricas de la base de datos
            print("🗄️  BASE DE DATOS - Resultados")
            print("-" * 80)
            db_metrics = get_database_metrics()
            if 'error' in db_metrics:
                print(f"❌ Error: {db_metrics['error']}")
            else:
                print(f"  Preguntas procesadas: {db_metrics['total_questions']}")
                print(f"  Total de requests: {db_metrics['total_requests']}")
                print(f"  Score promedio: {db_metrics['avg_score']:.4f}")
                print(f"  Tasa de regeneración: {db_metrics['regeneration_rate']:.2f}%")
            print()
            
            print("-" * 80)
            print("Actualizando en 5 segundos... (Ctrl+C para detener)")
            
            time.sleep(5)
            
    except KeyboardInterrupt:
        print("\n\n✅ Monitoreo detenido por el usuario")
        print()

if __name__ == "__main__":
    monitor_loop()
