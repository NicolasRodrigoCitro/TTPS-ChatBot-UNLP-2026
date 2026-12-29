"""Backoffice de documentos: búsqueda para el agente y carga de contenido repetido.

Qdrant, los embeddings y la conversión del PDF se reemplazan por dobles: los tests prueban
la lógica del controlador, no esos servicios.
"""

import io

import pytest

from src.core.auth.user import User
from src.core.board.document import Document
from src.web.controllers import document_controller


class FakeEmbeddings:
    calls = 0

    def get_embedding(self, text, prefix="", role=None):
        return [0.0]

    def get_embeddings(self, texts, batch_size=10, prefix="", role=None):
        FakeEmbeddings.calls += 1
        return [[i] for i in range(len(texts))]


def search_hit(text, document_id, chunk_index, title="Sección", score=0.8):
    return {
        "id": f"{document_id}-{chunk_index}",
        "score": score,
        "payload": {
            "pageContent": text,
            "document_id": document_id,
            "chunk_index": chunk_index,
            "section_title": title,
            "title": f"Documento {document_id}",
            "filename": f"doc{document_id}.pdf",
        },
    }


class FakeQdrant:
    hits = []
    siblings = []
    fingerprint_owner = None
    inserted = None
    similar = None  # función vector -> resultados, para la comparación de fragmentos al subir

    def search_similar(self, query_vector, limit=5, document_id=None):
        if FakeQdrant.similar:
            return FakeQdrant.similar(query_vector)[:limit]
        return FakeQdrant.hits[:limit]

    def get_chunks_by_section(self, section_base, document_id):
        return FakeQdrant.siblings

    def find_document_by_fingerprint(self, fingerprint):
        return FakeQdrant.fingerprint_owner

    def get_chunks_by_document(self, document_id, limit=100):
        return [c for c in FakeQdrant.hits if c["payload"]["document_id"] == document_id][:limit]

    def insert_chunks(self, chunks, embeddings, batch_size=100):
        FakeQdrant.inserted = chunks
        return True


@pytest.fixture(autouse=True)
def fakes(monkeypatch, tmp_path):
    FakeEmbeddings.calls = 0
    FakeQdrant.hits, FakeQdrant.siblings = [], []
    FakeQdrant.fingerprint_owner, FakeQdrant.inserted, FakeQdrant.similar = None, None, None
    monkeypatch.setattr(document_controller, "EmbeddingService", FakeEmbeddings)
    monkeypatch.setattr(document_controller, "QdrantService", FakeQdrant)
    monkeypatch.setattr(document_controller, "UPLOAD_FOLDER", str(tmp_path))
    monkeypatch.setattr(
        document_controller,
        "process_pdf_file",
        lambda path, metadata: [
            {"id": f"c{i}", "text": t, "pageContent": t, "metadata": dict(metadata, chunk_index=i)}
            for i, t in enumerate(["Fundamentación de la materia " * 5, "Evaluación con dos parciales " * 8])
        ],
    )


# ---- /document/api/search ----

def test_search_drops_repeated_text_and_returns_title(client):
    FakeQdrant.hits = [
        search_hit("Evaluación: dos parciales y un final.", 1, 11),
        search_hit("**Evaluación:** dos parciales y un final.", 2, 11),  # el mismo contenido en otro documento
        search_hit("Bibliografía: apunte de la cátedra.", 1, 7),
    ]
    data = client.post("/document/api/search", json={"query": "evaluación"}).get_json()
    texts = [r["texto"] for r in data["resultados"]]
    assert texts == ["Evaluación: dos parciales y un final.", "Bibliografía: apunte de la cátedra."]
    assert data["resultados"][0]["titulo"] == "Documento 1"


def test_search_is_capped_even_when_sections_are_expanded(client):
    FakeQdrant.hits = [search_hit("Programa, unidad 1", 1, 5, title="PROGRAMA (parte 1)")]
    FakeQdrant.siblings = [search_hit(f"Programa, unidad {i}", 1, 5 + i, title=f"PROGRAMA (parte {i})") for i in range(1, 12)]
    data = client.post("/document/api/search", json={"query": "programa"}).get_json()
    assert data["total_resultados"] == document_controller.MAX_SEARCH_RESULTS


# ---- /document/create: contenido repetido ----

@pytest.fixture
def admin(app, client, session, monkeypatch):
    # La configuración de testing no define SECRET_KEY: sin ella no hay sesión de login.
    monkeypatch.setitem(app.config, "SECRET_KEY", "test")
    user = User(nombre="Ada", apellido="Lovelace", email="ada@example.com", password_hash="x")
    session.add(user)
    session.commit()
    with client.session_transaction() as s:
        s["user_id"] = user.id
    return user


def upload(client, title):
    return client.post(
        "/document/create",
        data={"title": title, "description": "Propuesta", "file": (io.BytesIO(b"%PDF-1.4 nuevo"), "propuesta.pdf")},
        content_type="multipart/form-data",
    )


def flashes(client):
    with client.session_transaction() as s:
        return [message for _, message in s.get("_flashes", [])]


def test_upload_with_known_fingerprint_is_rejected_before_embeddings(client, session, admin, tmp_path):
    existing = Document(title="Matemática 3 - 2025", description="d", file_path="/no/existe.pdf", uploaded_by=admin.id)
    session.add(existing)
    session.commit()
    FakeQdrant.fingerprint_owner = (existing.id, "Matemática 3 - 2025")

    response = upload(client, "Otra copia")

    assert response.status_code == 302 and response.headers["Location"].endswith("/document/create")
    assert any("Matemática 3 - 2025" in m and "versión nueva" in m for m in flashes(client))
    assert FakeEmbeddings.calls == 0
    assert FakeQdrant.inserted is None
    assert session.query(Document).filter_by(title="Otra copia").count() == 0
    assert list(tmp_path.iterdir()) == []


def test_upload_matching_an_orphan_index_is_rejected(client, session, admin):
    # Mismo texto que un documento indexado en Qdrant que ya no está en la base (por ejemplo,
    # tras reset-db). El vector i es el del fragmento i del PDF nuevo.
    texts = ["Fundamentación de la materia " * 5, "Evaluación con dos parciales " * 8]
    FakeQdrant.similar = lambda vector: [search_hit(texts[vector[0]], 99, vector[0], score=0.9)]

    upload(client, "Copia de un índice huérfano")

    assert any("document_id 99" in m for m in flashes(client))
    assert FakeQdrant.inserted is None
    assert session.query(Document).filter_by(title="Copia de un índice huérfano").count() == 0


def test_upload_new_content_is_indexed_with_its_fingerprint(client, session, admin):
    upload(client, "Documento nuevo")

    assert FakeQdrant.inserted is not None
    fingerprints = {c["metadata"]["content_fingerprint"] for c in FakeQdrant.inserted}
    assert len(fingerprints) == 1 and len(fingerprints.pop()) == 64
    assert session.query(Document).filter_by(title="Documento nuevo").count() == 1


def test_upload_matching_old_chunks_with_a_reused_id_is_reported_as_orphan(client, session, admin):
    # Tras reset-db, el documento actual con ese id es otro: el mensaje no debe nombrarlo.
    current = Document(title="Reglamento", description="d", file_path="/no/existe.pdf", uploaded_by=admin.id)
    session.add(current)
    session.commit()
    FakeQdrant.fingerprint_owner = (current.id, "Matemática 3 - 2025")

    upload(client, "Matemática 3 otra vez")

    messages = flashes(client)
    assert any("Matemática 3 - 2025" in m and f"document_id {current.id}" in m for m in messages)
    assert not any("'Reglamento'" in m for m in messages)


# ---- /document/create: título obligatorio ----

@pytest.mark.parametrize("title, expected", [
    ("", "obligatorio"),
    ("   ", "obligatorio"),
    ("---", "letra o un número"),
    ("a" * 121, "120 caracteres"),
])
def test_upload_with_invalid_title_is_rejected(client, session, admin, tmp_path, title, expected):
    response = upload(client, title)

    assert response.status_code == 302 and response.headers["Location"].endswith("/document/create")
    assert any(expected in m for m in flashes(client))
    assert FakeQdrant.inserted is None
    assert session.query(Document).count() == 0
    assert list(tmp_path.iterdir()) == []


def test_upload_without_title_field_is_rejected(client, session, admin):
    client.post(
        "/document/create",
        data={"description": "Propuesta", "file": (io.BytesIO(b"%PDF-1.4 nuevo"), "propuesta.pdf")},
        content_type="multipart/form-data",
    )

    assert any("obligatorio" in m for m in flashes(client))
    assert session.query(Document).count() == 0


def test_upload_with_a_used_title_is_rejected_ignoring_case_and_spaces(client, session, admin):
    session.add(Document(title="Calendario 2026", description="d", file_path="/no/existe.pdf", uploaded_by=admin.id))
    session.commit()

    upload(client, "  calendario   2026 ")

    assert any("ya está en uso" in m for m in flashes(client))
    assert FakeQdrant.inserted is None
    assert session.query(Document).count() == 1


def test_upload_saves_the_same_title_in_the_database_and_qdrant(client, session, admin):
    # qdrant-orphans compara los dos títulos: si difieren, informa un huérfano que no existe.
    upload(client, "  Calendario   2026 ")

    assert session.query(Document).one().title == "Calendario 2026"
    assert {c["metadata"]["title"] for c in FakeQdrant.inserted} == {"Calendario 2026"}


# ---- /document/<id>/chunks: fragmentos de un documento ----

@pytest.fixture
def document(session, admin):
    doc = Document(title="Reglamento", description="d", file_path="/no/existe.pdf", uploaded_by=admin.id)
    session.add(doc)
    session.commit()
    return doc


def test_chunks_page_shows_the_full_text_in_order(client, document):
    long_text = "Segundo fragmento. " + "x" * 1400 + " final"
    FakeQdrant.hits = [
        search_hit(long_text, document.id, 1, title="Promoción"),
        search_hit("Primer <b>fragmento</b>", document.id, 0, title="Cursada"),
        search_hit("De otro documento", document.id + 1, 0),
    ]

    response = client.get(f"/document/{document.id}/chunks")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Reglamento" in html and long_text in html
    assert "Primer &lt;b&gt;fragmento&lt;/b&gt;" in html  # el texto del PDF no se interpreta como HTML
    assert html.index("Cursada") < html.index("Promoción")
    assert "De otro documento" not in html


def test_chunks_page_without_chunks_explains_it(client, document):
    response = client.get(f"/document/{document.id}/chunks")

    assert response.status_code == 200
    assert "No se encontraron fragmentos" in response.get_data(as_text=True)


def test_chunks_page_requires_login(client, document):
    with client.session_transaction() as s:
        s.clear()

    assert client.get(f"/document/{document.id}/chunks").status_code == 302


def test_document_list_links_to_the_chunks_page(client, document):
    html = client.get("/document/").get_data(as_text=True)

    assert f'href="/document/{document.id}/chunks"' in html
