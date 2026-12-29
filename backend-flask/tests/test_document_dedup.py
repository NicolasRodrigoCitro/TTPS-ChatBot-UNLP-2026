"""Contenido repetido en los documentos indexados (src/utils/document_dedup.py)."""

from src.utils.document_dedup import (
    content_fingerprint,
    dedupe_hits,
    find_near_duplicate,
    normalize_text,
)


def hit(text, document_id=1, score=0.5):
    return {"score": score, "payload": {"pageContent": text, "document_id": document_id, "title": f"Doc {document_id}"}}


class FakeQdrant:
    """search_similar devuelve, para el vector i, el resultado preparado en la posición i."""

    def __init__(self, results):
        self.results = results

    def search_similar(self, query_vector, limit=5, document_id=None):
        return self.results[query_vector[0]][:limit]


def chunks_from(texts):
    return [{"text": t} for t in texts]


LONG_TEXTS = [f"Sección {i}: " + "contenido de la propuesta de enseñanza " * (i + 1) for i in range(6)]


def test_normalize_text_ignores_format_accents_and_case():
    assert normalize_text("**FUNDAMENTACIÓN**\n_Introducir_  al alumno") == "fundamentacion introducir al alumno"


def test_fingerprint_is_equal_for_same_content_with_different_format():
    a = content_fingerprint(["**Matemática III**", "Año 2025"])
    b = content_fingerprint(["MATEMATICA  III", "año 2025", "   "])
    assert a == b
    assert a != content_fingerprint(["Matemática IV", "Año 2025"])


def test_dedupe_hits_keeps_first_of_each_text_in_order():
    hits = [hit("Evaluación: dos parciales", 1), hit("**Evaluación:** dos parciales", 2), hit("Bibliografía", 1)]
    assert [h["payload"]["document_id"] for h in dedupe_hits(hits)] == [1, 1]
    assert dedupe_hits(hits)[1]["payload"]["pageContent"] == "Bibliografía"


def test_near_duplicate_found_when_longest_chunks_match_one_document():
    chunks = chunks_from(LONG_TEXTS)
    # Vector i -> el texto i ya indexado en el documento 7 (otro prefijo de embedding, score bajo).
    qdrant = FakeQdrant({i: [hit(LONG_TEXTS[i], 7, score=0.9)] for i in range(6)})
    embeddings = [[i] for i in range(6)]
    assert find_near_duplicate(qdrant, chunks, embeddings) == (7, "Doc 7")


def test_near_duplicate_found_by_score_when_text_differs_slightly():
    chunks = chunks_from(LONG_TEXTS)
    qdrant = FakeQdrant({i: [hit(LONG_TEXTS[i] + " (copia)", 3, score=0.995)] for i in range(6)})
    assert find_near_duplicate(qdrant, chunks, [[i] for i in range(6)]) == (3, "Doc 3")


def test_no_duplicate_when_only_some_chunks_match():
    chunks = chunks_from(LONG_TEXTS)
    # Solo 2 de los 5 fragmentos más largos coinciden (por ejemplo, un encabezado común de plantilla).
    results = {i: [hit("otro contenido", 4, score=0.6)] for i in range(6)}
    results[5] = [hit(LONG_TEXTS[5], 4)]
    results[4] = [hit(LONG_TEXTS[4], 4)]
    assert find_near_duplicate(FakeQdrant(results), chunks, [[i] for i in range(6)]) is None


def test_no_duplicate_when_collection_is_empty():
    chunks = chunks_from(LONG_TEXTS)
    qdrant = FakeQdrant({i: [] for i in range(6)})
    assert find_near_duplicate(qdrant, chunks, [[i] for i in range(6)]) is None
