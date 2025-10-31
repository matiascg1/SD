<<<<<<< HEAD
# Directorio de Datos

Este directorio contiene el dataset de Yahoo! Answers y la base de datos de resultados.

## Dataset de Yahoo! Answers

### Descarga

Descarga el dataset desde Kaggle:
- **URL**: https://www.kaggle.com/datasets/jarupula/yahoo-answers-dataset
- **Archivos necesarios**: `test.csv` o `train.csv`

### Instalación

1. Ve a la página de Kaggle y descarga el dataset
2. Extrae el archivo ZIP
3. Copia `test.csv` a este directorio (`data/test.csv`)

\`\`\`bash
# Ejemplo de comandos
cd data/
# Coloca aquí tu archivo test.csv descargado
\`\`\`

### Formato del Dataset

El archivo CSV debe tener el siguiente formato (sin cabecera):

\`\`\`
class_index,title,content,best_answer
\`\`\`

**Columnas:**
- `class_index` (int): Categoría de la pregunta (1-10)
- `title` (str): Título de la pregunta
- `content` (str): Contenido detallado de la pregunta
- `best_answer` (str): Mejor respuesta seleccionada por la comunidad

**Ejemplo de fila:**
\`\`\`
4,"How to learn Python?","I want to start learning Python programming. What are the best resources?","Start with the official Python tutorial at python.org, then practice on sites like LeetCode."
\`\`\`

### Categorías

El dataset de Yahoo! Answers tiene 10 categorías principales:
1. Society & Culture
2. Science & Mathematics
3. Health
4. Education & Reference
5. Computers & Internet
6. Sports
7. Business & Finance
8. Entertainment & Music
9. Family & Relationships
10. Politics & Government

## Base de Datos de Resultados

El archivo `results.db` se genera automáticamente cuando ejecutas el sistema.

### Estructura de la Tabla

\`\`\`sql
CREATE TABLE query_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id TEXT NOT NULL UNIQUE,
    question_title TEXT,
    question_content TEXT,
    original_best_answer TEXT,
    llm_generated_answer TEXT,
    quality_score REAL,
    request_count INTEGER DEFAULT 1,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
\`\`\`

### Consultar Resultados

Puedes consultar los resultados usando SQLite:

\`\`\`bash
# Abrir la base de datos
sqlite3 data/results.db

# Ver todas las consultas
SELECT * FROM query_results;

# Ver estadísticas
SELECT 
    COUNT(*) as total_queries,
    AVG(quality_score) as avg_score,
    MAX(request_count) as max_repetitions
FROM query_results;

# Ver las preguntas más consultadas
SELECT question_title, request_count, quality_score
FROM query_results
ORDER BY request_count DESC
LIMIT 10;

# Ver las respuestas con mejor score
SELECT question_title, quality_score, llm_generated_answer
FROM query_results
ORDER BY quality_score DESC
LIMIT 10;
\`\`\`

## Archivos en este Directorio

- `test.csv` - Dataset de Yahoo! Answers (debes descargarlo)
- `results.db` - Base de datos SQLite con resultados (se genera automáticamente)
- `README.md` - Este archivo

build: ## Construye las imágenes Docker
	docker-compose build

up: ## Inicia todos los servicios
	docker-compose up

up-d: ## Inicia todos los servicios en segundo plano
	docker-compose up -d

down: ## Detiene todos los servicios
	docker-compose down

down-v: ## Detiene todos los servicios y elimina volúmenes
	docker-compose down -v

logs: ## Muestra los logs de todos los servicios
	docker-compose logs -f

logs-app: ## Muestra solo los logs de la aplicación
	docker-compose logs -f app

logs-redis: ## Muestra solo los logs de Redis
	docker-compose logs -f redis

test: ## Ejecuta el script de verificación de configuración
	python scripts/test_setup.py

test-cache: ## Prueba el sistema de caché
	python -m src.cache_system

test-llm: ## Prueba el conector LLM
	python -m src.llm_connector

test-score: ## Prueba el calculador de scores
	python -m src.score_calculator

test-store: ## Prueba el almacenamiento
	python -m src.data_store

test-utils: ## Prueba las utilidades
	python -m src.utils

install: ## Instala las dependencias Python localmente
	pip install -r requirements.txt

clean: ## Limpia archivos temporales y caché
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.log" -delete

clean-db: ## Elimina la base de datos de resultados
	rm -f data/results.db
	@echo "Base de datos eliminada. Se creará una nueva al ejecutar el sistema."

clean-all: clean down-v clean-db ## Limpia todo (archivos, contenedores, volúmenes, DB)

restart: down up ## Reinicia todos los servicios

shell-app: ## Abre una shell en el contenedor de la aplicación
	docker-compose exec app /bin/bash

shell-redis: ## Abre una shell de Redis
	docker-compose exec redis redis-cli

status: ## Muestra el estado de los servicios
	docker-compose ps

stats: ## Muestra estadísticas de uso de recursos
	docker stats

query-db: ## Abre SQLite para consultar la base de datos
	sqlite3 data/results.db

# Comandos de desarrollo
dev-setup: install ## Configura el entorno de desarrollo
	@echo "Verificando configuración..."
	@python scripts/test_setup.py

dev-run: ## Ejecuta la aplicación localmente (sin Docker)
	python src/main.py

# Comandos de análisis
analyze-results: ## Muestra estadísticas de los resultados
	@echo "Analizando resultados..."
	@sqlite3 data/results.db "SELECT COUNT(*) as total_queries, AVG(quality_score) as avg_score, MAX(request_count) as max_repetitions FROM query_results;"

top-questions: ## Muestra las preguntas más consultadas
	@echo "Top 10 preguntas más consultadas:"
	@sqlite3 data/results.db "SELECT question_title, request_count FROM query_results ORDER BY request_count DESC LIMIT 10;"

best-scores: ## Muestra las respuestas con mejor score
	@echo "Top 10 respuestas con mejor score:"
	@sqlite3 data/results.db "SELECT question_title, quality_score FROM query_results ORDER BY quality_score DESC LIMIT 10;"
=======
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
>>>>>>> local-work
