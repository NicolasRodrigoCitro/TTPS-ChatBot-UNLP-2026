from pydoc import text
from sys import prefix

import requests
import os
from typing import List
import numpy as np

# Cada modelo espera un prefijo distinto según el texto sea un fragmento de documento o una
# consulta. Usar el de otro modelo (antes se usaba el de e5 con nomic) empeora la búsqueda.
E5_PREFIXES = {"document": "passage: ", "query": "query: "}
NOMIC_PREFIXES = {"document": "search_document: ", "query": "search_query: "}


class EmbeddingService:
    """Servicio para generar embeddings usando HuggingFace API con fallback a local"""
    
    def __init__(self):
        self.hf_token = os.getenv("HUGGINGFACE_API_TOKEN")
        self.model = "intfloat/multilingual-e5-large"
        self.api_url = f"https://router.huggingface.co/hf-inference/models/{self.model}"
        self.local_service = None
        
        if not self.hf_token:
            print("⚠️  HUGGINGFACE_API_TOKEN no está configurado, usando embeddings locales")
            self._init_local_service()
    
    def _init_local_service(self):
        """Inicializa el servicio de embeddings local como fallback"""
        try:
            self.local_service = LocalEmbeddingService()
        except Exception as e:
            raise ValueError(f"No se puede inicializar ni API remota ni local: {str(e)}")
    
    def get_embeddings(self, texts: List[str], batch_size: int = 10, prefix: str = "", role: str = None) -> List[List[float]]:
        """
        Obtiene embeddings para una lista de textos
        
        Args:
            texts: Lista de textos a embedear
            batch_size: Tamaño del batch para la API
            prefix: prefijo explícito; si se omite, se usa el del modelo según role
            role: "document" (fragmentos al indexar) o "query" (consultas)
            
        Returns:
            Lista de embeddings (vectores)
        """
        # Si no hay token, usar servicio local
        if not self.hf_token:
            return self.local_service.get_embeddings(texts, batch_size=32, prefix=prefix, role=role)
        original_texts = texts
        prefix = prefix or E5_PREFIXES.get(role, "")
        if prefix:
            texts = [f"{prefix}{t}" for t in texts]
        
        all_embeddings = []
        
        # Procesar en batches para no sobrecargar la API
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            print(f"🔄 Procesando batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1}")
            
            try:
                response = requests.post(
                    self.api_url,
                    headers={"Authorization": f"Bearer {self.hf_token}"},
                    json={"inputs": batch},
                    timeout=120
                )
                
                if response.status_code != 200:
                    error_text = response.text[:200] if response.text else "Empty response"
                    print(f"❌ API error ({response.status_code}): {error_text}")
                    print("🔄 Cambiando a embeddings locales...")
                    self._init_local_service()
                    return self.local_service.get_embeddings(original_texts, batch_size=32, role=role)
                
                batch_embeddings = response.json()
                
                # Si es un solo texto, viene como array directo, si son múltiples como array de arrays
                if isinstance(batch_embeddings[0], (int, float)):
                    all_embeddings.append(batch_embeddings)
                else:
                    all_embeddings.extend(batch_embeddings)
                
            except (requests.exceptions.RequestException, ValueError) as e:
                print(f"⚠️  Error con API remota: {str(e)}")
                print("🔄 Cambiando a embeddings locales...")
                self._init_local_service()
                return self.local_service.get_embeddings(original_texts, batch_size=32, role=role)
        
        return all_embeddings
    
    def get_embedding(self, text: str, prefix: str = "", role: str = None) -> List[float]:
        return self.get_embeddings([text], prefix=prefix, role=role)[0]


# Opción alternativa: Usar modelo local (más rápido pero requiere más recursos)
class LocalEmbeddingService:
    """Servicio para generar embeddings localmente usando Ollama"""
    
    def __init__(self):
        self.ollama_url = os.getenv("OLLAMA_URL", "http://172.17.0.1:11434").rstrip("/")
        self.model = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
        print(f"📥 Usando embeddings locales con Ollama ({self.model})...")
    
    def prefix_for(self, role: str = None) -> str:
        """Prefijo que espera el modelo local; nomic-embed-text los necesita, otros no."""
        if self.model.startswith("nomic-embed-text"):
            return NOMIC_PREFIXES.get(role, "")
        return ""

    def get_embeddings(self, texts: List[str], batch_size: int = 32, prefix: str = "", role: str = None) -> List[List[float]]:
        if not texts:
            return []
        prefix = prefix or self.prefix_for(role)
        if prefix:
            texts = [f"{prefix}{t}" for t in texts]
        print(f"🔄 Generando embeddings con Ollama para {len(texts)} textos...")
        
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            response = requests.post(
                f"{self.ollama_url}/api/embed",
                json={"model": self.model, "input": batch},
                timeout=120
            )
            response.raise_for_status()
            all_embeddings.extend(response.json()["embeddings"])
            
        return all_embeddings
    
    def get_embedding(self, text: str, prefix: str = "", role: str = None) -> List[float]:
        return self.get_embeddings([text], prefix=prefix, role=role)[0]