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