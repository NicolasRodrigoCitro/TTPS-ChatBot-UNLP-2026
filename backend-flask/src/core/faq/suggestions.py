"""Sugerencias de preguntas frecuentes a partir de las consultas reales (US #22, specs/faq.md).

A pedido del administrador: se toman las consultas de los estudiantes de un rango de fechas,
se descartan las que no sirven como pregunta pública y se agrupan por similitud de sentido
(embeddings). Sin modelo de lenguaje en este paso, y nada se guarda: se recalcula en cada pedido.
"""

import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

import numpy as np
from sqlalchemy import select

from src.core.config_service import get_config
from src.core.database import db
from src.core.faq.faq import FaqConsulta
from src.core.conversation.message import Mensaje

ENABLED_KEY = "faq_suggestions_enabled"
AUTHOR_USER = "USUARIO"
MIN_LENGTH = 10
# Tope de consultas distintas por pedido: cada una pide un embedding a Ollama.
MAX_TEXTS = 2000
MAX_EXAMPLES = 5

# Datos personales detectables (US #22, regla 4). Antes se quitan las fechas y los montos
# con "$", que si no parecerían DNI o teléfonos. Ante la duda se descarta: un número como
# 1.500.000 sin "$" cuenta como DNI.
_NOT_PERSONAL = re.compile(r"\b\d{1,4}[-./]\d{1,2}[-./]\d{1,4}\b|\$\s*[\d.,]+")
_PERSONAL = [
    re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"),                    # correo
    re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}\b"),                    # DNI (7 u 8 dígitos)
    re.compile(r"(?:\+\d{1,3}[ -]?)?\b\d{2,4}[ -]?\d{3,4}[ -]?\d{4}\b"),  # teléfono con característica
    re.compile(r"\b\d{3,4}-\d{4}\b"),                               # teléfono local (4555-1234)
    re.compile(r"\b\d{5}/\d\b"),                                   # legajo UNLP (12345/6)
    re.compile(r"\blegajo\s*(?:n[°º.]?\s*)?\d+", re.IGNORECASE),     # "legajo 1234"
]
_BAD_WORDS_FILE = Path(__file__).with_name("malas_palabras.txt")


def suggestions_enabled() -> bool:
    return get_config(ENABLED_KEY, "false") == "true"


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def _bad_words() -> set[str]:
    lines = _BAD_WORDS_FILE.read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.startswith("#")}


def exclusion_reason(text: str, bad_words: set[str] | None = None) -> str | None:
    """Por qué una consulta no puede ser una pregunta frecuente, o None si sirve."""
    if len(text.strip()) < MIN_LENGTH:
        return "corta"
    numbers = _NOT_PERSONAL.sub(" ", text)
    if any(pattern.search(numbers) for pattern in _PERSONAL):
        return "datos personales"
    words = set(re.findall(r"\w+", _normalize(text)))
    if words & (bad_words if bad_words is not None else _bad_words()):
        return "malas palabras"
    return None


@dataclass
class Group:
    representative: str
    conversations: int
    examples: list[str]


@dataclass
class Result:
    groups: list[Group] = field(default_factory=list)
    considered: int = 0          # consultas que pasaron los filtros
    excluded: dict[str, int] = field(default_factory=dict)
    truncated: bool = False      # hubo más de MAX_TEXTS consultas distintas


def candidate_queries(start: datetime, end: datetime) -> list[tuple[str, uuid.UUID]]:
    """Consultas de estudiantes en [start, end), sin las que vinieron de elegir una pregunta frecuente."""
    from_faq = select(FaqConsulta.mensaje_id)
    rows = db.session.execute(
        select(Mensaje.contenido, Mensaje.conversacion_id)
        .where(
            Mensaje.autor == AUTHOR_USER,
            Mensaje.fecha_hora >= start,
            Mensaje.fecha_hora < end,
            Mensaje.id.not_in(from_faq),
        )
        .order_by(Mensaje.fecha_hora.desc())
    ).all()
    return [(content, conversation_id) for content, conversation_id in rows]


def group_queries(
    queries: list[tuple[str, uuid.UUID]],
    embed: Callable[[list[str]], list[list[float]]],
    threshold: float,
    min_conversations: int,
) -> Result:
    """Filtra y agrupa. `embed` recibe textos y devuelve un vector por texto."""
    result = Result()
    bad_words = _bad_words()
    # Mismo texto (sin distinguir mayúsculas ni espacios): un solo embedding, con sus conversaciones.
    conversations_of: dict[str, set] = {}
    shown: dict[str, str] = {}
    for text, conversation_id in queries:
        reason = exclusion_reason(text, bad_words)
        if reason:
            result.excluded[reason] = result.excluded.get(reason, 0) + 1
            continue
        result.considered += 1
        key = " ".join(_normalize(text).split())
        shown.setdefault(key, " ".join(text.split()))
        conversations_of.setdefault(key, set()).add(conversation_id)

    # Primero las más repetidas: así abren los grupos.
    keys = sorted(conversations_of, key=lambda k: -len(conversations_of[k]))
    if len(keys) > MAX_TEXTS:
        keys, result.truncated = keys[:MAX_TEXTS], True
    if not keys:
        return result

    vectors = np.asarray(embed([shown[k] for k in keys]), dtype=float)
    if vectors.ndim != 2 or len(vectors) != len(keys):
        raise ValueError(f"se pidieron {len(keys)} embeddings y llegaron {len(vectors)}")
    vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)

    # Agrupado voraz: cada texto va al grupo de centroide más parecido si supera el umbral.
    members: list[list[int]] = []
    sums: list[np.ndarray] = []
    for index, vector in enumerate(vectors):
        if sums:
            centroids = np.asarray(sums)
            centroids /= np.maximum(np.linalg.norm(centroids, axis=1, keepdims=True), 1e-12)
            similarity = centroids @ vector
            best = int(np.argmax(similarity))
            if similarity[best] >= threshold:
                members[best].append(index)
                sums[best] = sums[best] + vector
                continue
        members.append([index])
        sums.append(vector.copy())

    for group_members, total in zip(members, sums):
        conversations = set().union(*(conversations_of[keys[i]] for i in group_members))
        if len(conversations) < min_conversations:
            continue
        centroid = total / max(np.linalg.norm(total), 1e-12)
        # Representativa: la más repetida y, a igualdad, la más cercana al centro del grupo.
        ordered = sorted(group_members, key=lambda i: (-len(conversations_of[keys[i]]), -float(vectors[i] @ centroid)))
        result.groups.append(Group(
            representative=shown[keys[ordered[0]]],
            conversations=len(conversations),
            examples=[shown[keys[i]] for i in ordered[1:MAX_EXAMPLES + 1]],
        ))
    result.groups.sort(key=lambda group: -group.conversations)
    return result


def embed_for_clustering(texts: list[str]) -> list[list[float]]:
    """Embeddings con Ollama; nomic-embed-text usa el prefijo de agrupado, igual para todos."""
    from src.utils.embeddings import EmbeddingService

    service = EmbeddingService()
    prefix = "clustering: " if service.model.startswith("nomic-embed-text") else ""
    return service.get_embeddings(texts, prefix=prefix)


def suggest(start: datetime, end: datetime, threshold: float, min_conversations: int) -> Result:
    return group_queries(candidate_queries(start, end), embed_for_clustering, threshold, min_conversations)
