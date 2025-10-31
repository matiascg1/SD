# Sistema de Análisis de Preguntas y Respuestas con LLM

Sistema distribuido asíncrono para comparar respuestas generadas por un LLM con el dataset histórico de Yahoo! Answers, implementando procesamiento de flujos con Apache Kafka y Apache Flink.

## Arquitectura del Sistema

### Componentes Principales

1. **Generador de Tráfico Asíncrono** (`async_traffic_generator.py`)
   - Selecciona preguntas del dataset de Yahoo! Answers
   - Verifica caché en Redis antes de procesar
   - Envía preguntas pendientes a Kafka para procesamiento asíncrono

2. **Consumidor LLM** (`kafka_consumer_llm.py`)
   - Consume preguntas desde el tópico `questions-pending`
   - Consulta al LLM (Ollama/Gemini/Groq) para generar respuestas
   - Clasifica errores y los enruta a tópicos específicos
   - Publica respuestas exitosas al tópico `llm-responses-success`

3. **Procesador de Calidad con Flink** (`flink_quality_processor.py`)
   - Consume respuestas exitosas del LLM
   - Calcula score de calidad usando similitud de coseno (TF-IDF)
   - Filtra respuestas por umbral de calidad (0.6)
   - Reenvía respuestas de baja calidad para regeneración
   - Publica respuestas validadas al tópico `responses-validated`

4. **Consumidor de Reintentos** (`kafka_consumer_retry.py`)
   - Maneja errores de rate limit y sobrecarga del LLM
   - Implementa estrategias de backoff exponencial
   - Limita reintentos a 5 intentos máximo por pregunta

5. **Consumidor de Almacenamiento** (`kafka_consumer_storage.py`)
   - Persiste respuestas validadas en SQLite
   - Actualiza caché en Redis para consultas futuras

### Topología de Tópicos Kafka

\`\`\`
questions-pending           → Preguntas nuevas o para regenerar
llm-responses-success       → Respuestas exitosas del LLM
llm-errors-rate-limit       → Errores de límite de cuota (429)
llm-errors-overload         → Errores de sobrecarga del servidor (503)
llm-errors-general          → Otros errores del LLM
responses-validated         → Respuestas que superaron el umbral de calidad
\`\`\`

### Flujo de Datos

\`\`\`
┌─────────────────────┐
│ Traffic Generator   │
│  (async_traffic_    │
│   generator.py)     │
└──────────┬──────────┘
           │
           ▼
    ┌──────────────┐
    │    Redis     │ ◄──────────────────────┐
    │   (Cache)    │                        │
    └──────────────┘                        │
           │                                │
           │ Cache Miss                     │
           ▼                                │
    ┌──────────────────────┐               │
    │  Kafka Topic:        │               │
    │  questions-pending   │               │
    └──────────┬───────────┘               │
               │                            │
               ▼                            │
    ┌──────────────────────┐               │
    │   LLM Consumer       │               │
    │ (kafka_consumer_     │               │
    │      llm.py)         │               │
    └──────────┬───────────┘               │
               │                            │
      ┌────────┴────────┐                  │
      │                 │                  │
      ▼                 ▼                  │
┌──────────┐    ┌──────────────────┐      │
│  Error   │    │  Kafka Topic:    │      │
│ Topics   │    │ llm-responses-   │      │
│          │    │    success       │      │
└────┬─────┘    └────────┬─────────┘      │
     │                   │                │
     ▼                   ▼                │
┌──────────────┐  ┌──────────────────┐   │
│   Retry      │  │  Flink Quality   │   │
│  Consumer    │  │   Processor      │   │
└──────┬───────┘  └────────┬─────────┘   │
       │                   │              │
       │          ┌────────┴────────┐     │
       │          │                 │     │
       │          ▼                 ▼     │
       │    ┌──────────┐    ┌──────────┐ │
       │    │ Low      │    │ High     │ │
       │    │ Quality  │    │ Quality  │ │
       │    └────┬─────┘    └────┬─────┘ │
       │         │               │        │
       └─────────┴───────────────┘        │
                 │                        │
                 ▼                        │
          ┌──────────────────┐           │
          │  Kafka Topic:    │           │
          │ responses-       │           │
          │  validated       │           │
          └────────┬─────────┘           │
                   │                     │
                   ▼                     │
          ┌──────────────────┐          │
          │   Storage        │          │
          │   Consumer       │──────────┘
          └──────────────────┘
                   │
                   ▼
          ┌──────────────────┐
          │    SQLite DB     │
          └──────────────────┘
\`\`\`

## Estrategias de Reintento

### 1. Rate Limit (Error 429)
- **Estrategia**: Delay fijo de 30 segundos
- **Reintentos**: Máximo 5 intentos
- **Justificación**: Los límites de cuota suelen tener ventanas de tiempo fijas

### 2. Sobrecarga del Servidor (Error 503)
- **Estrategia**: Backoff exponencial (2^intento segundos)
- **Reintentos**: Máximo 5 intentos
- **Justificación**: Permite que el servidor se recupere gradualmente

### 3. Respuestas de Baja Calidad
- **Estrategia**: Regeneración inmediata
- **Reintentos**: Máximo 3 regeneraciones
- **Justificación**: Evita ciclos infinitos mientras mejora la calidad

## Requisitos Previos

- Docker y Docker Compose
- Ollama instalado y corriendo (o API keys para Gemini/Groq)
- Python 3.9+ (para desarrollo local)

## Instalación y Despliegue

### 1. Clonar el Repositorio

\`\`\`bash
git clone <repository-url>
cd Distribuidos
\`\`\`

### 2. Configurar Variables de Entorno

Crear archivo `.env` en la raíz del proyecto:

\`\`\`env
# LLM Configuration
LLM_PROVIDER=OLLAMA
OLLAMA_HOST=http://host.docker.internal:11434
OLLAMA_MODEL_NAME=llama3.2

# Quality Threshold
QUALITY_SCORE_THRESHOLD=0.6
MAX_RETRY_ATTEMPTS=3

# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS=kafka:9092
KAFKA_TOPIC_QUESTIONS=questions-pending
KAFKA_TOPIC_RESPONSES_SUCCESS=llm-responses-success
KAFKA_TOPIC_RESPONSES_VALIDATED=responses-validated
KAFKA_TOPIC_ERROR_RATE_LIMIT=llm-errors-rate-limit
KAFKA_TOPIC_ERROR_OVERLOAD=llm-errors-overload
KAFKA_TOPIC_ERROR_GENERAL=llm-errors-general

# Retry Strategies
RETRY_RATE_LIMIT_DELAY=30
RETRY_OVERLOAD_BASE_DELAY=2
RETRY_OVERLOAD_MULTIPLIER=2
RETRY_MAX_ATTEMPTS=5

# Redis Configuration
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Database
SQLITE_DB_PATH=data/results.db
\`\`\`

### 3. Iniciar Ollama (si usas LLM local)

\`\`\`bash
# En una terminal separada
ollama serve

# Descargar el modelo
ollama pull llama3.2
\`\`\`

### 4. Construir y Levantar los Contenedores

\`\`\`bash
# Construir las imágenes
docker-compose build

# Levantar todos los servicios
docker-compose up -d

# Verificar que todos estén corriendo
docker-compose ps
\`\`\`

Deberías ver estos servicios corriendo:
- zookeeper
- kafka
- kafka-ui
- redis
- traffic-generator
- llm-consumer
- retry-consumer
- storage-consumer
- flink-jobmanager
- flink-taskmanager
- flink-quality-processor

### 5. Iniciar el Procesamiento

\`\`\`bash
# El generador de tráfico se inicia automáticamente
# Para ver los logs:
docker-compose logs -f traffic-generator
docker-compose logs -f llm-consumer
docker-compose logs -f flink-quality-processor
\`\`\`

## Monitoreo del Sistema

### Interfaces Web

- **Kafka UI**: http://localhost:8080
  - Ver tópicos y mensajes en tiempo real
  - Monitorear lag de consumidores
  - Inspeccionar mensajes individuales

- **Flink Dashboard**: http://localhost:8081
  - Ver jobs en ejecución
  - Métricas de throughput y latencia
  - Backpressure y checkpoints

### Logs de Contenedores

\`\`\`bash
# Ver todos los logs
docker-compose logs -f

# Ver logs específicos
docker-compose logs -f llm-consumer
docker-compose logs -f flink-quality-processor
docker-compose logs -f storage-consumer
docker-compose logs -f retry-consumer
\`\`\`

### Verificar Resultados en la Base de Datos

\`\`\`bash
docker-compose exec traffic-generator python scripts/analyze_results.py
\`\`\`

## Scripts de Análisis

### Generar Estadísticas

\`\`\`bash
docker-compose exec traffic-generator python scripts/analyze_results.py
\`\`\`

Genera:
- Total de respuestas procesadas
- Score promedio, mínimo y máximo
- Distribución de scores
- Tasa de regeneración
- Cache hit rate

### Generar Gráficos

\`\`\`bash
docker-compose exec traffic-generator python scripts/generate_plots.py
\`\`\`

Genera gráficos en `data/plots/`:
- Distribución de scores de calidad
- Evolución temporal de scores
- Tasa de reintentos por tipo de error
- Throughput del sistema

### Monitoreo en Tiempo Real

\`\`\`bash
docker-compose exec traffic-generator python scripts/monitor_system.py
\`\`\`

Muestra métricas en tiempo real:
- Mensajes en cada tópico de Kafka
- Lag de consumidores
- Throughput actual
- Errores recientes

## Detener el Sistema

\`\`\`bash
# Detener todos los contenedores
docker-compose down

# Detener y eliminar volúmenes (limpia datos)
docker-compose down -v
\`\`\`

## Estructura del Proyecto

\`\`\`
Distribuidos/
├── config/
│   ├── experiments.yaml      # Configuración de experimentos
│   └── settings.py           # Configuración global
├── data/
│   ├── results.db           # Base de datos SQLite
│   └── plots/               # Gráficos generados
├── scripts/
│   ├── analyze_results.py   # Script de análisis
│   ├── generate_plots.py    # Generación de gráficos
│   └── monitor_system.py    # Monitoreo en tiempo real
├── src/
│   ├── async_traffic_generator.py
│   ├── kafka_consumer_llm.py
│   ├── kafka_consumer_retry.py
│   ├── kafka_consumer_storage.py
│   ├── flink_quality_processor.py
│   ├── llm_connector.py
│   ├── score_calculator.py
│   ├── data_store.py
│   └── kafka_producer.py
├── docker-compose.yml
├── Dockerfile
├── Dockerfile.flink
├── .env
└── README.md
\`\`\`

## Troubleshooting

### Problema: Contenedores no inician

\`\`\`bash
# Ver logs de error
docker-compose logs

# Reconstruir imágenes
docker-compose build --no-cache
docker-compose up -d
\`\`\`

### Problema: Error de conexión con Ollama

\`\`\`bash
# Verificar que Ollama esté corriendo
ollama list

# Verificar que el modelo esté descargado
ollama pull llama3.2
\`\`\`

### Problema: Kafka no está listo

\`\`\`bash
# Esperar a que Kafka esté completamente iniciado (30-60 segundos)
docker-compose logs kafka

# Reiniciar consumidores si es necesario
docker-compose restart llm-consumer retry-consumer storage-consumer
\`\`\`

### Problema: Flink job no inicia

\`\`\`bash
# Ver logs de Flink
docker-compose logs flink-jobmanager
docker-compose logs flink-quality-processor

# Reiniciar Flink
docker-compose restart flink-jobmanager flink-taskmanager flink-quality-processor
\`\`\`

## Métricas y Análisis

El sistema recopila las siguientes métricas:

- **Latencia**: Tiempo desde que se envía una pregunta hasta que se persiste la respuesta
- **Throughput**: Preguntas procesadas por segundo
- **Cache Hit Rate**: Porcentaje de preguntas respondidas desde caché
- **Score Promedio**: Calidad promedio de las respuestas generadas
- **Tasa de Regeneración**: Porcentaje de respuestas que requirieron regeneración
- **Tasa de Reintentos**: Porcentaje de preguntas que requirieron reintentos por errores

## Contribuciones

Este proyecto fue desarrollado como parte del curso de Sistemas Distribuidos.

## Licencia

MIT License
