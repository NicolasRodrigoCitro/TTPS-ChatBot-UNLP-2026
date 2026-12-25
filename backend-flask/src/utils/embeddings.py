import os
from typing import List

import requests

# nomic-embed-text espera un prefijo distinto según el texto sea un fragmento de documento o
# una consulta. Omitirlo, o usar el de otro modelo, empeora la búsqueda.
NOMIC_PREFIXES = {"document": "search_document: ", "query": "search_query: "}


class EmbeddingService:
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
