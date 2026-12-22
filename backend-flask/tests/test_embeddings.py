"""Prefijos de embeddings según el modelo (src/utils/embeddings.py)."""

from src.utils import embeddings
from src.utils.embeddings import EmbeddingService, LocalEmbeddingService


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
        texts = json.get("input") or json.get("inputs")
        sent.append((url, texts))
        return FakeResponse({"embeddings": [[0.0]] * len(texts)} if "api/embed" in url else [[0.0]] * len(texts))

    monkeypatch.setattr(embeddings.requests, "post", fake_post)
    return sent


def test_nomic_uses_its_document_and_query_prefixes(monkeypatch):
    monkeypatch.delenv("HUGGINGFACE_API_TOKEN", raising=False)
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    sent = capture_posts(monkeypatch)
    service = EmbeddingService()
    service.get_embeddings(["Evaluación"], role="document")
    service.get_embedding("¿cómo se evalúa?", role="query")
    assert sent[0][1] == ["search_document: Evaluación"]
    assert sent[1][1] == ["search_query: ¿cómo se evalúa?"]


def test_other_local_models_get_no_prefix(monkeypatch):
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "mxbai-embed-large")
    assert LocalEmbeddingService().prefix_for("document") == ""


def test_e5_uses_passage_and_query_and_fallback_does_not_double_prefix(monkeypatch):
    monkeypatch.setenv("HUGGINGFACE_API_TOKEN", "token")
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    sent = capture_posts(monkeypatch)
    service = EmbeddingService()
    service.get_embeddings(["Evaluación"], role="document")
    assert sent[0][1] == ["passage: Evaluación"]

    # Si la API remota falla, el modelo local recibe el texto original con su propio prefijo.
    def failing_then_local(url, json=None, headers=None, timeout=None):
        if "huggingface" in url:
            return FakeResponse(None, status_code=503)
        sent.append((url, json["input"]))
        return FakeResponse({"embeddings": [[0.0]]})

    monkeypatch.setattr(embeddings.requests, "post", failing_then_local)
    service.get_embedding("¿cómo se evalúa?", role="query")
    assert sent[-1][1] == ["search_query: ¿cómo se evalúa?"]
