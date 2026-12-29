"""Detección de contenido repetido en los documentos indexados en Qdrant.

Dos documentos con distinto nombre pueden tener el mismo contenido (el mismo PDF subido dos
veces, o una copia guardada de nuevo). Si los dos quedan indexados, la búsqueda devuelve cada
fragmento dos veces y el agente responde con información duplicada. Este módulo lo evita en
dos momentos:

- Al subir: una huella del texto extraído (rápida, antes de calcular embeddings) y una
  comparación de los fragmentos más largos contra Qdrant (para copias casi idénticas y para
  documentos indexados antes de que existiera la huella).
- Al buscar: se descartan los fragmentos con el mismo texto.
"""

import hashlib
import re
import unicodedata

# Un fragmento de muestra cuenta como repetido si su texto normalizado es igual al del
# fragmento más parecido de Qdrant, o si la similitud de coseno llega a este umbral.
NEAR_DUPLICATE_SCORE = 0.99
# Proporción de fragmentos de muestra repetidos en un mismo documento para considerarlo copia.
NEAR_DUPLICATE_RATIO = 0.8
SAMPLE_SIZE = 5


def normalize_text(text):
    """Minúsculas, sin tildes, sin signos ni formato Markdown y con espacios simples."""
    text = unicodedata.normalize("NFD", (text or "").lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[\W_]+", " ", text).strip()


def content_fingerprint(texts):
    """Huella SHA-256 del contenido de un documento a partir del texto de sus fragmentos."""
    normalized = (normalize_text(t) for t in texts)
    return hashlib.sha256("\n".join(t for t in normalized if t).encode("utf-8")).hexdigest()


def dedupe_hits(hits):
    """Conserva el primer resultado de cada texto distinto, en el orden recibido."""
    seen = set()
    unique = []
    for hit in hits:
        key = normalize_text(hit["payload"].get("pageContent", ""))
        if key and key in seen:
            continue
        seen.add(key)
        unique.append(hit)
    return unique


def find_near_duplicate(qdrant_service, chunks, embeddings):
    """Devuelve (document_id, título indexado) de un documento con el mismo contenido, o None.

    Compara los fragmentos más largos del documento nuevo (los más característicos) con el
    fragmento más parecido de Qdrant.
    """
    candidates = sorted(
        (i for i, c in enumerate(chunks) if normalize_text(c["text"])),
        key=lambda i: len(chunks[i]["text"]),
        reverse=True,
    )[:SAMPLE_SIZE]
    if not candidates:
        return None

    votes = {}
    titles = {}
    for i in candidates:
        hits = qdrant_service.search_similar(query_vector=embeddings[i], limit=1)
        if not hits:
            continue
        hit = hits[0]
        same_text = normalize_text(hit["payload"].get("pageContent", "")) == normalize_text(chunks[i]["text"])
        document_id = hit["payload"].get("document_id")
        if document_id is not None and (same_text or hit["score"] >= NEAR_DUPLICATE_SCORE):
            votes[document_id] = votes.get(document_id, 0) + 1
            titles.setdefault(document_id, hit["payload"].get("title"))

    if not votes:
        return None
    document_id, count = max(votes.items(), key=lambda item: item[1])
    if count / len(candidates) < NEAR_DUPLICATE_RATIO:
        return None
    return document_id, titles.get(document_id)
