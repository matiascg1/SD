import os
from dotenv import load_dotenv

load_dotenv()

<<<<<<< HEAD
DATA_PATH = os.getenv("DATA_PATH", "data/test.csv")

=======

# Data Configuration
DATA_PATH = os.getenv("DATA_PATH", "data/test.csv")

# Cache Configuration (Redis)
>>>>>>> local-work
CACHE_HOST = os.getenv("CACHE_HOST", "localhost")
CACHE_PORT = int(os.getenv("CACHE_PORT", "6379"))
CACHE_DB = int(os.getenv("CACHE_DB", "0"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
CACHE_POLICY = os.getenv("CACHE_POLICY", "LRU")
CACHE_MAX_SIZE = int(os.getenv("CACHE_MAX_SIZE", "10000"))

<<<<<<< HEAD
=======
# LLM Provider Configuration
>>>>>>> local-work
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "OLLAMA")  

# Gemini (Google)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-2.0-flash-exp")

# Ollama (Local)
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL_NAME", "llama3.2")  

# Groq 
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL_NAME = os.getenv("GROQ_MODEL_NAME", "llama-3.3-70b-versatile")

<<<<<<< HEAD
DB_TYPE = os.getenv("DB_TYPE", "SQLITE")
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "data/results.db")

# POSTGRES_DB_USER = os.getenv("POSTGRES_DB_USER")
# POSTGRES_DB_PASSWORD = os.getenv("POSTGRES_DB_PASSWORD")
# POSTGRES_DB_HOST = os.getenv("POSTGRES_DB_HOST")
# POSTGRES_DB_PORT = int(os.getenv("POSTGRES_DB_PORT", "5432"))
# POSTGRES_DB_NAME = os.getenv("POSTGRES_DB_NAME")

=======
# Database Configuration
DB_TYPE = os.getenv("DB_TYPE", "SQLITE")
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "data/results.db")

# Traffic Configuration
>>>>>>> local-work
TRAFFIC_DISTRIBUTION_TYPE = os.getenv("TRAFFIC_DISTRIBUTION_TYPE", "POISSON")
TRAFFIC_LAMBDA = float(os.getenv("TRAFFIC_LAMBDA", "0.1"))
TRAFFIC_NUM_REQUESTS = int(os.getenv("TRAFFIC_NUM_REQUESTS", "50"))
TRAFFIC_MAX_DELAY_SECONDS = int(os.getenv("TRAFFIC_MAX_DELAY_SECONDS", "20"))
<<<<<<< HEAD
=======

# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC_NEW_QUESTIONS = os.getenv("KAFKA_TOPIC_NEW_QUESTIONS", "new-questions")
KAFKA_TOPIC_LLM_RESPONSES = os.getenv("KAFKA_TOPIC_LLM_RESPONSES", "llm-responses")
KAFKA_TOPIC_RETRY_OVERLOAD = os.getenv("KAFKA_TOPIC_RETRY_OVERLOAD", "retry-overload")
KAFKA_TOPIC_RETRY_RATE_LIMIT = os.getenv("KAFKA_TOPIC_RETRY_RATE_LIMIT", "retry-rate-limit")
KAFKA_TOPIC_VALIDATED_RESULTS = os.getenv("KAFKA_TOPIC_VALIDATED_RESULTS", "validated-results")
KAFKA_TOPIC_LOW_QUALITY = os.getenv("KAFKA_TOPIC_LOW_QUALITY", "low-quality-responses")
KAFKA_GROUP_ID_LLM = os.getenv("KAFKA_GROUP_ID_LLM", "llm-consumer-group")
KAFKA_GROUP_ID_RETRY = os.getenv("KAFKA_GROUP_ID_RETRY", "retry-consumer-group")
KAFKA_GROUP_ID_STORAGE = os.getenv("KAFKA_GROUP_ID_STORAGE", "storage-consumer-group")

# Flink Configuration
FLINK_JOBMANAGER_HOST = os.getenv("FLINK_JOBMANAGER_HOST", "localhost")
FLINK_JOBMANAGER_PORT = int(os.getenv("FLINK_JOBMANAGER_PORT", "8081"))
FLINK_PARALLELISM = int(os.getenv("FLINK_PARALLELISM", "2"))

# Quality Threshold Configuration
QUALITY_SCORE_THRESHOLD = float(os.getenv("QUALITY_SCORE_THRESHOLD", "0.3"))
MAX_RETRY_ATTEMPTS = int(os.getenv("MAX_RETRY_ATTEMPTS", "3"))

# Retry Strategy Configuration
RETRY_OVERLOAD_INITIAL_DELAY = int(os.getenv("RETRY_OVERLOAD_INITIAL_DELAY", "5"))
RETRY_OVERLOAD_MAX_DELAY = int(os.getenv("RETRY_OVERLOAD_MAX_DELAY", "60"))
RETRY_OVERLOAD_BACKOFF_FACTOR = int(os.getenv("RETRY_OVERLOAD_BACKOFF_FACTOR", "2"))
RETRY_RATE_LIMIT_DELAY = int(os.getenv("RETRY_RATE_LIMIT_DELAY", "30"))

# Logging Configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
>>>>>>> local-work
