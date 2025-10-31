import os
import json
import logging
import time
from datetime import datetime
from kafka import KafkaConsumer
import redis
from src.data_store import DataStore

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
SOURCE_TOPIC = os.getenv("KAFKA_TOPIC_VALIDATED_RESULTS", "validated-results")

# Redis configuration for cache
CACHE_HOST = os.getenv("CACHE_HOST", "redis")
CACHE_PORT = int(os.getenv("CACHE_PORT", "6379"))
CACHE_DB = int(os.getenv("CACHE_DB", "0"))
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "3600"))

def _to_ts(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace('Z',''))
    except Exception:
        return None

def run():
    logger.info("🚀 Storage Consumer iniciado. Esperando conexión a Kafka...")
    
    time.sleep(15)
    
    logger.info(f"  Source topic: {SOURCE_TOPIC}")
    logger.info(f"  Bootstrap servers: {BOOTSTRAP}")
    
    consumer = KafkaConsumer(
        SOURCE_TOPIC,
        bootstrap_servers=BOOTSTRAP,
        enable_auto_commit=True,
        auto_offset_reset='earliest',
        value_deserializer=lambda v: json.loads(v.decode('utf-8')),
        group_id='storage-consumer',
        max_poll_interval_ms=600000,  # 10 minutos
        session_timeout_ms=60000,  # 1 minuto
        heartbeat_interval_ms=20000,  # 20 segundos
        fetch_min_bytes=1,
        fetch_max_wait_ms=500
    )
    
    store = DataStore()
    
    redis_client = redis.Redis(
        host=CACHE_HOST,
        port=CACHE_PORT,
        db=CACHE_DB,
        decode_responses=True
    )
    
    logger.info("✓ Conexiones establecidas (Kafka + Database + Redis)")
    logger.info(f"📥 Escuchando tópico: {SOURCE_TOPIC}")
    
    processed_count = 0
    empty_polls = 0

    while True:
        messages = consumer.poll(timeout_ms=2000, max_records=10)
        
        if not messages:
            empty_polls += 1
            if empty_polls % 30 == 0:  # Cada minuto
                logger.info(f"⏳ Esperando mensajes... ({empty_polls} polls vacíos)")
            continue
        
        # Reset contador de polls vacíos
        empty_polls = 0
        
        for topic_partition, records in messages.items():
            logger.info(f"📨 Recibidos {len(records)} mensajes de {topic_partition}")
            
            for msg in records:
                data = msg.value
                question_id = data.get('question_id', 'unknown')

                # timestamps
                t_ingest = _to_ts(data.get('t_ingest'))
                t_llm_end = _to_ts(data.get('t_llm_end'))
                t_quality_end = _to_ts(data.get('t_quality_end'))

                # latencias
                lat_llm_ms = (t_llm_end - t_ingest).total_seconds()*1000 if t_ingest and t_llm_end else None
                lat_quality_ms = (t_quality_end - t_llm_end).total_seconds()*1000 if t_llm_end and t_quality_end else None
                lat_e2e_ms = (t_quality_end - t_ingest).total_seconds()*1000 if t_ingest and t_quality_end else None

                # attempt / decision
                retry_count = int(data.get('retry_count', 0))
                decision = data.get('decision', 'accept' if data.get('quality_score', 1) >= 0 else 'unknown')

                store.upsert_result({
                    "question_id": question_id,
                    "question_title": data.get("question_title"),
                    "question_content": data.get("question_content"),
                    "original_best_answer": data.get("original_best_answer"),
                    "llm_generated_answer": data.get("llm_generated_answer"),
                    "quality_score": float(data.get("quality_score", -1)) if data.get("quality_score") is not None else None,
                    "decision": decision,
                    "attempt_no": retry_count,
                    "prev_error": data.get("previous_error"),
                    "t_ingest": data.get("t_ingest"),
                    "t_llm_end": data.get("t_llm_end"),
                    "t_quality_end": data.get("t_quality_end"),
                    "lat_llm_ms": lat_llm_ms,
                    "lat_quality_ms": lat_quality_ms,
                    "lat_e2e_ms": lat_e2e_ms
                })
                
                try:
                    cache_key = f"question:{question_id}"
                    cache_value = json.dumps({
                        "quality_score": data.get("quality_score"),
                        "decision": decision,
                        "stored_at": datetime.utcnow().isoformat()
                    })
                    redis_client.setex(cache_key, CACHE_TTL, cache_value)
                    logger.debug(f"✓ Cache actualizado para {question_id}")
                except Exception as e:
                    logger.warning(f"Error actualizando cache para {question_id}: {e}")
                
                processed_count += 1
                
                if processed_count % 10 == 0:
                    logger.info(f"📊 Resultados almacenados: {processed_count}")

if __name__ == "__main__":
    run()
