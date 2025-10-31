<<<<<<< HEAD
import google.generativeai as genai
import ollama
from config import settings
import os
import time
import random

class LLMConnector:
    def __init__(self):
        self.provider = settings.LLM_PROVIDER.upper()
        self.model = None
        self.max_retries = 5
        self.base_delay = 1
        self.max_delay = 30
        self.last_request_time = 0
        self.min_request_interval = 3.0
        self.consecutive_errors = 0
        self.max_consecutive_errors = 3
        self.groq_client = None
        self.ollama_client = None

        if self.provider == "GEMINI":
            api_key = settings.GEMINI_API_KEY
            if not api_key:
                raise ValueError("GEMINI_API_KEY no configurada en .env para el proveedor GEMINI.")
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(settings.GEMINI_MODEL_NAME)
            print(f"LLMConnector inicializado: Google Gemini, Modelo: {settings.GEMINI_MODEL_NAME}")
            print(f"Rate limiting habilitado: {self.min_request_interval}s entre requests")
            
        elif self.provider == "OLLAMA":
            self.min_request_interval = 0 
            self.ollama_host = settings.OLLAMA_HOST
            self.ollama_model_name = settings.OLLAMA_MODEL_NAME
            self.ollama_client = ollama.Client(host=self.ollama_host)
            try:
                models = self.ollama_client.list()
                if not any(m['name'].startswith(self.ollama_model_name) for m in models['models']):
                    print(f"Advertencia: El modelo '{self.ollama_model_name}' no está disponible en Ollama.")
                    print(f"Por favor, ejecuta: ollama pull {self.ollama_model_name}")
                print(f"LLMConnector inicializado: Ollama (Local), Host: {self.ollama_host}, Modelo: {self.ollama_model_name}")
                print("Sin límites de rate - Modelo local")
            except Exception as e:
                print(f"Error al conectar con Ollama: {e}")
                print("Asegúrate de que Ollama esté corriendo: ollama serve")
                
        elif self.provider == "GROQ":
            try:
                from groq import Groq
            except ImportError:
                raise ImportError("La librería 'groq' no está instalada. Ejecuta: pip install groq")
            
            api_key = settings.GROQ_API_KEY
            if not api_key:
                raise ValueError("GROQ_API_KEY no configurada en .env para el proveedor GROQ.")
            self.groq_client = Groq(api_key=api_key)
            self.groq_model_name = settings.GROQ_MODEL_NAME
            self.min_request_interval = 0.5  
            print(f"LLMConnector inicializado: Groq, Modelo: {self.groq_model_name}")
            print(f"Rate limiting habilitado: {self.min_request_interval}s entre requests")
            print("Groq ofrece límites generosos en su tier gratuito")
            
        else:
            raise ValueError(f"Proveedor de LLM '{self.provider}' no soportado. Usa 'GEMINI', 'OLLAMA' o 'GROQ'.")

    def _wait_for_rate_limit(self):
        if self.min_request_interval == 0:
            return
            
        if self.consecutive_errors >= self.max_consecutive_errors:
            extra_wait = 30
            print(f"[Rate Limit] Detectados {self.consecutive_errors} errores consecutivos. Pausa extendida de {extra_wait}s...")
            time.sleep(extra_wait)
            self.consecutive_errors = 0
        
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_request_interval:
            sleep_time = self.min_request_interval - time_since_last_request
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()

    def _handle_retry_with_backoff(self, attempt: int) -> float:
        delay = min(self.base_delay * (2.5 ** attempt), self.max_delay)
        jitter = delay * 0.20 * (random.random() * 2 - 1)
        final_delay = max(2, delay + jitter)
        
        print(f"[Retry {attempt + 1}/{self.max_retries}] Esperando {final_delay:.2f}s antes de reintentar...")
        return final_delay

    def generate_answer(self, question_title: str, question_content: str) -> str:
        prompt = f"Question: {question_title}\n\nDetails: {question_content}\n\nPlease provide a concise and helpful answer:"

        for attempt in range(self.max_retries):
            try:
                if self.provider in ["GEMINI", "GROQ"]:
                    self._wait_for_rate_limit()
                
                if self.provider == "GEMINI":
                    response = self.model.generate_content(prompt)
                    self.consecutive_errors = 0
                    return response.text.strip()
                    
                elif self.provider == "OLLAMA":
                    response = self.ollama_client.chat(
                        model=self.ollama_model_name,
                        messages=[{'role': 'user', 'content': prompt}]
                    )
                    self.consecutive_errors = 0
                    return response['message']['content'].strip()
                    
                elif self.provider == "GROQ":
                    response = self.groq_client.chat.completions.create(
                        model=self.groq_model_name,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.7,
                        max_tokens=1024
                    )
                    self.consecutive_errors = 0
                    return response.choices[0].message.content.strip()
                    
            except Exception as e:
                self.consecutive_errors += 1
                error_str = str(e).lower()
                
                if '429' in error_str or 'rate limit' in error_str or 'quota' in error_str:
                    if attempt < self.max_retries - 1:
                        delay = self._handle_retry_with_backoff(attempt)
                        time.sleep(delay)
                        continue
                    else:
                        print(f"Error 429: Se alcanzó el límite de rate limit después de {self.max_retries} intentos.")
                        return "[Error: Rate limit excedido - Por favor espera unos minutos e intenta de nuevo]"
                
                elif '500' in error_str or 'internal server error' in error_str:
                    if attempt < self.max_retries - 1:
                        print(f"Error del servidor (500). Reintentando...")
                        time.sleep(self.base_delay * (attempt + 1))
                        continue
                    else:
                        return "[Error: Error del servidor - No se pudo generar respuesta]"
                
                elif 'connection' in error_str or 'timeout' in error_str:
                    if attempt < self.max_retries - 1:
                        print(f"Error de conexión. Reintentando...")
                        time.sleep(self.base_delay)
                        continue
                    else:
                        return "[Error: Error de conexión - Verifica tu conexión a internet]"
                
                else:
                    print(f"Error al generar respuesta con {self.provider}: {e}")
                    return f"[Error: No se pudo generar respuesta - {str(e)}]"
        
        return "[Error: No se pudo generar respuesta después de múltiples intentos]"

if __name__ == "__main__":
    print("--- Probando src/llm_connector.py ---")

    try:
        llm = LLMConnector()
        
        test_question_title = "What is the capital of France?"
        test_question_content = "I need to know for my geography class."
        
        print(f"\nGenerando respuesta para: '{test_question_title}'")
        answer = llm.generate_answer(test_question_title, test_question_content)
        print(f"Respuesta del LLM: {answer}")
        
        assert len(answer) > 0, "La respuesta no debería estar vacía."
        print("\nPrueba de LLMConnector completada exitosamente.")
    except Exception as e:
        print(f"\nError en la prueba: {e}")
        print("Asegúrate de tener configurado correctamente el .env y el proveedor de LLM.")
=======
import os
import json
import time
import random
from datetime import datetime
from typing import Optional, Dict, Any
import logging

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LLMError(Exception):
    """Excepción base para errores del LLM"""
    def __init__(self, message: str, error_type: str = "general"):
        super().__init__(message)
        self.error_type = error_type

class RateLimitError(LLMError):
    """Error de límite de cuota (429)"""
    def __init__(self, message: str):
        super().__init__(message, "rate_limit")

class OverloadError(LLMError):
    """Error de sobrecarga del servidor (503)"""
    def __init__(self, message: str):
        super().__init__(message, "overload")

class ImprovedLLMConnector:
    """
    Conector mejorado para LLM con manejo robusto de errores
    y clasificación específica para Kafka
    """
    
    def __init__(self):
        self.provider = os.getenv('LLM_PROVIDER', 'OLLAMA').upper()
        self.max_retries = 3
        self.base_delay = 1
        self.max_delay = 30
        
        # Configuración específica por proveedor
        if self.provider == "OLLAMA":
            self.ollama_host = os.getenv('OLLAMA_HOST', 'http://host.docker.internal:11434')
            self.ollama_model = os.getenv('OLLAMA_MODEL_NAME', 'llama3.2')
            self._init_ollama()
        elif self.provider == "GEMINI":
            self.gemini_api_key = os.getenv('GEMINI_API_KEY')
            self.gemini_model = os.getenv('GEMINI_MODEL_NAME', 'gemini-pro')
            self._init_gemini()
        elif self.provider == "GROQ":
            self.groq_api_key = os.getenv('GROQ_API_KEY')
            self.groq_model = os.getenv('GROQ_MODEL_NAME', 'llama3-8b-8192')
            self._init_groq()
        else:
            raise ValueError(f"Proveedor LLM no soportado: {self.provider}")
            
        logger.info(f"LLM Connector inicializado: {self.provider}")
    
    def _init_ollama(self):
        """Inicializar cliente Ollama"""
        try:
            import ollama
            self.ollama_client = ollama.Client(host=self.ollama_host)
            logger.info(f"Cliente Ollama configurado: {self.ollama_host}")
        except ImportError:
            raise ImportError("Librería 'ollama' no instalada. Ejecuta: pip install ollama")
    
    def _init_gemini(self):
        """Inicializar cliente Gemini"""
        try:
            import google.generativeai as genai
            if not self.gemini_api_key:
                raise ValueError("GEMINI_API_KEY no configurada")
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model_obj = genai.GenerativeModel(self.gemini_model)
            logger.info(f"Cliente Gemini configurado: {self.gemini_model}")
        except ImportError:
            raise ImportError("Librería 'google-generativeai' no instalada")
    
    def _init_groq(self):
        """Inicializar cliente Groq"""
        try:
            from groq import Groq
            if not self.groq_api_key:
                raise ValueError("GROQ_API_KEY no configurada")
            self.groq_client = Groq(api_key=self.groq_api_key)
            logger.info(f"Cliente Groq configurado: {self.groq_model}")
        except ImportError:
            raise ImportError("Librería 'groq' no instalada")
    
    def _classify_error(self, error: Exception) -> str:
        """
        Clasifica el error para determinar el tipo de manejo
        
        Returns:
            str: 'rate_limit', 'overload', o 'general'
        """
        error_str = str(error).lower()
        
        # Errores de rate limit (429)
        if any(keyword in error_str for keyword in [
            '429', 'rate limit', 'quota', 'too many requests',
            'rate_limit_exceeded', 'quota_exceeded'
        ]):
            return 'rate_limit'
        
        # Errores de sobrecarga (503, 502, 504)
        if any(keyword in error_str for keyword in [
            '503', '502', '504', 'service unavailable', 
            'bad gateway', 'gateway timeout', 'overload',
            'server overloaded', 'temporarily unavailable'
        ]):
            return 'overload'
        
        # Otros errores
        return 'general'
    
    def _simulate_realistic_errors(self) -> Optional[Exception]:
        """
        Simula errores realistas para testing (solo en modo desarrollo)
        """
        if os.getenv('SIMULATE_LLM_ERRORS', 'false').lower() != 'true':
            return None
        
        # 10% probabilidad de error
        if random.random() < 0.1:
            error_type = random.choice(['rate_limit', 'overload', 'general'])
            
            if error_type == 'rate_limit':
                return Exception("HTTP 429: Rate limit exceeded. Please try again later.")
            elif error_type == 'overload':
                return Exception("HTTP 503: Service temporarily unavailable due to overload.")
            else:
                return Exception("HTTP 500: Internal server error.")
        
        return None
    
    def generate_answer(self, question_title: str, question_content: str) -> str:
        """
        Genera respuesta usando el LLM configurado
        
        Args:
            question_title: Título de la pregunta
            question_content: Contenido de la pregunta
            
        Returns:
            str: Respuesta generada
            
        Raises:
            RateLimitError: Error de límite de cuota
            OverloadError: Error de sobrecarga del servidor
            LLMError: Otros errores del LLM
        """
        # Simular errores en modo desarrollo
        simulated_error = self._simulate_realistic_errors()
        if simulated_error:
            error_type = self._classify_error(simulated_error)
            if error_type == 'rate_limit':
                raise RateLimitError(str(simulated_error))
            elif error_type == 'overload':
                raise OverloadError(str(simulated_error))
            else:
                raise LLMError(str(simulated_error), error_type)
        
        prompt = self._build_prompt(question_title, question_content)
        
        try:
            if self.provider == "OLLAMA":
                return self._generate_ollama(prompt)
            elif self.provider == "GEMINI":
                return self._generate_gemini(prompt)
            elif self.provider == "GROQ":
                return self._generate_groq(prompt)
            else:
                raise LLMError(f"Proveedor no implementado: {self.provider}")
                
        except Exception as e:
            error_type = self._classify_error(e)
            
            if error_type == 'rate_limit':
                raise RateLimitError(str(e))
            elif error_type == 'overload':
                raise OverloadError(str(e))
            else:
                raise LLMError(str(e), error_type)
    
    def _build_prompt(self, title: str, content: str) -> str:
        """Construye el prompt para el LLM"""
        if content and content.strip():
            return f"Question: {title}\n\nDetails: {content}\n\nPlease provide a concise and helpful answer:"
        else:
            return f"Question: {title}\n\nPlease provide a concise and helpful answer:"
    
    def _generate_ollama(self, prompt: str) -> str:
        """Genera respuesta usando Ollama"""
        try:
            response = self.ollama_client.chat(
                model=self.ollama_model,
                messages=[{'role': 'user', 'content': prompt}]
            )
            return response['message']['content'].strip()
        except Exception as e:
            logger.error(f"Error en Ollama: {e}")
            raise
    
    def _generate_gemini(self, prompt: str) -> str:
        """Genera respuesta usando Gemini"""
        try:
            response = self.gemini_model_obj.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error(f"Error en Gemini: {e}")
            raise
    
    def _generate_groq(self, prompt: str) -> str:
        """Genera respuesta usando Groq"""
        try:
            response = self.groq_client.chat.completions.create(
                model=self.groq_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=1024
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"Error en Groq: {e}")
            raise

# Función de conveniencia para mantener compatibilidad
def create_llm_connector() -> ImprovedLLMConnector:
    """Crea una instancia del conector LLM mejorado"""
    return ImprovedLLMConnector()

if __name__ == "__main__":
    # Test del conector
    print("=== Test del LLM Connector Mejorado ===")
    
    try:
        connector = ImprovedLLMConnector()
        
        # Test básico
        answer = connector.generate_answer(
            "What is the capital of France?",
            "I need to know for my geography homework."
        )
        print(f"Respuesta: {answer}")
        
        # Test con simulación de errores
        os.environ['SIMULATE_LLM_ERRORS'] = 'true'
        
        for i in range(5):
            try:
                answer = connector.generate_answer(
                    f"Test question {i}",
                    "This is a test question."
                )
                print(f"Test {i}: OK - {answer[:50]}...")
            except RateLimitError as e:
                print(f"Test {i}: Rate limit error - {e}")
            except OverloadError as e:
                print(f"Test {i}: Overload error - {e}")
            except LLMError as e:
                print(f"Test {i}: General error - {e}")
        
        print("Test completado exitosamente")
        
    except Exception as e:
        print(f"Error en test: {e}")
>>>>>>> local-work
