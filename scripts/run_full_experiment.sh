#!/bin/bash

# Script para ejecutar un experimento completo del sistema distribuido

set -e

echo "=========================================="
echo "  EXPERIMENTO SISTEMA DISTRIBUIDO"
echo "=========================================="
echo ""

# Configuración
NUM_QUESTIONS=${1:-100}
QUALITY_THRESHOLD=${2:-0.6}
MAX_RETRIES=${3:-3}

echo "Configuración del experimento:"
echo "  - Número de preguntas: $NUM_QUESTIONS"
echo "  - Umbral de calidad: $QUALITY_THRESHOLD"
echo "  - Máximo de reintentos: $MAX_RETRIES"
echo ""

# Actualizar variables de entorno
export TRAFFIC_NUM_REQUESTS=$NUM_QUESTIONS
export QUALITY_SCORE_THRESHOLD=$QUALITY_THRESHOLD
export MAX_RETRY_ATTEMPTS=$MAX_RETRIES

# Limpiar datos anteriores
echo "🧹 Limpiando datos anteriores..."
rm -f data/results.sqlite3
docker-compose down -v

# Iniciar servicios de infraestructura
echo "🚀 Iniciando servicios de infraestructura..."
docker-compose up -d zookeeper kafka redis

# Esperar a que Kafka esté listo
echo "⏳ Esperando a que Kafka esté listo..."
sleep 30

# Iniciar servicios de procesamiento
echo "🚀 Iniciando servicios de procesamiento..."
docker-compose up -d llm-consumer retry-consumer storage-consumer flink-jobmanager flink-taskmanager flink-quality-processor

# Esperar a que los servicios estén listos
echo "⏳ Esperando a que los servicios estén listos..."
sleep 20

# Iniciar generador de tráfico
echo "🚀 Iniciando generador de tráfico..."
docker-compose up traffic-generator

# Esperar a que termine el procesamiento
echo "⏳ Esperando a que termine el procesamiento..."
sleep 60

# Generar análisis
echo "📊 Generando análisis..."
docker-compose exec -T storage-consumer python scripts/analyze_system.py

# Mostrar logs finales
echo ""
echo "📋 Logs finales:"
echo "----------------------------------------"
docker-compose logs --tail=20 traffic-generator
docker-compose logs --tail=20 llm-consumer
docker-compose logs --tail=20 flink-quality-processor

echo ""
echo "✅ Experimento completado"
echo "📁 Resultados disponibles en: data/results.sqlite3"
echo "📁 Análisis disponible en: reports/"
echo ""
echo "Para ver la UI de Kafka: http://localhost:8080"
echo "Para ver el dashboard de Flink: http://localhost:8081"
