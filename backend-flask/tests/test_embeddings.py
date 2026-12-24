"""Prefijos de embeddings según el modelo (src/utils/embeddings.py)."""

from src.utils import embeddings
from src.utils.embeddings import EmbeddingService


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload, self.status_code, self.text = payload, status_code, ""

    def json(self):
        return self.payload

    def raise_for_status(self):
        pass


def capture_posts(monkeypatch):
    sent = []

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.append((url, json["input"]))
        return FakeResponse({"embeddings": [[0.0]] * len(json["input"])})

    monkeypatch.setattr(embeddings.requests, "post", fake_post)
    return sent


def test_nomic_uses_its_document_and_query_prefixes(monkeypatch):
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    sent = capture_posts(monkeypatch)
    service = EmbeddingService()
    service.get_embeddings(["Evaluación"], role="document")
    service.get_embedding("¿cómo se evalúa?", role="query")
    assert sent[0][1] == ["search_document: Evaluación"]
    assert sent[1][1] == ["search_query: ¿cómo se evalúa?"]


def test_other_local_models_get_no_prefix(monkeypatch):
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "mxbai-embed-large")
    assert EmbeddingService().prefix_for("document") == ""
