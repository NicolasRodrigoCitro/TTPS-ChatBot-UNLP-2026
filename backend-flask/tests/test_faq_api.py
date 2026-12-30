"""Preguntas frecuentes en la API de chat (context/specs/faq.md, D-016, D-026)."""

import uuid

import pytest
from sqlalchemy import func, inspect, select, text

from src.core.conversation import chat_service
from src.core.conversation.conversation import Conversacion
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta
from src.core.faq.faq import Faq, FaqConsulta

API = "/api/v1/chat"


@pytest.fixture(autouse=True)
def _states(session):
    session.add_all([EstadoRespuesta(nombre=n) for n in ("OK", "TIMEOUT", "SIN_INFO", "ERROR_API")])
    session.commit()


@pytest.fixture(autouse=True)
def _fresh_registry(monkeypatch):
    monkeypatch.setattr(chat_service, "registry", chat_service.RequestRegistry())


@pytest.fixture
def agent(monkeypatch):
    """Reemplaza a n8n y registra lo que recibe."""
    calls = []

    def fake(message, session_id, faq=None):
        calls.append({"message": message, "sessionId": session_id, "faq": faq})
        return "Respuesta del agente"

    monkeypatch.setattr(chat_service.agent_client, "ask_agent", fake)
    return calls


def add_faq(session, pregunta="¿Cuándo abre la inscripción?", respuesta="Abre el 1 de marzo.",
            orden=0, estado="PUBLICADA"):
    faq = Faq(pregunta=pregunta, respuesta=respuesta, orden=orden, estado=estado)
    session.add(faq)
    session.commit()
    return faq


def ask(client, faq_id, conversation_id=None):
    return client.post(f"{API}/faqs/{faq_id}/ask", json={"conversation_id": conversation_id})


def send(client, conversation_id, message="¿Y hasta cuándo?", **extra):
    body = {"message": message, "conversation_id": conversation_id,
            "request_id": str(uuid.uuid4()), **extra}
    return client.post(f"{API}/messages", json=body)


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


# --- Listado ---------------------------------------------------------------------

def test_lists_only_published_in_order_and_at_most_six(client, session):
    published = [add_faq(session, f"Pregunta {i}", orden=10 - i) for i in range(7)]
    add_faq(session, "Borrador", orden=-1, estado="BORRADOR")
    add_faq(session, "Inactiva", orden=-1, estado="INACTIVA")

    response = client.get(f"{API}/faqs")

    assert response.status_code == 200
    faqs = response.get_json()["faqs"]
    # Orden ascendente: la de orden 4 (i = 6) primero; la de orden 10 (i = 0) queda fuera.
    assert [f["question"] for f in faqs] == [f"Pregunta {i}" for i in range(6, 0, -1)]
    assert faqs[0] == {"id": published[6].id, "question": "Pregunta 6",
                       "answer": "Abre el 1 de marzo."}


def test_lists_nothing_when_there_are_no_published_faqs(client, session):
    add_faq(session, estado="BORRADOR")
    assert client.get(f"{API}/faqs").get_json() == {"faqs": []}


# --- Elegir una pregunta frecuente --------------------------------------------------

def test_ask_without_conversation_creates_it_and_saves_the_marked_pair(client, session, agent):
    faq = add_faq(session)

    response = ask(client, faq.id)

    assert response.status_code == 200
    data = response.get_json()
    conversation = session.get(Conversacion, uuid.UUID(data["conversation_id"]))
    assert conversation.titulo == "¿Cuándo abre la inscripción?"
    assert data["user_message"] == {**data["user_message"], "author": "user",
                                    "content": faq.pregunta, "status": None, "faq_id": faq.id}
    assert data["reply"] == {**data["reply"], "author": "assistant",
                             "content": faq.respuesta, "status": "ok", "faq_id": faq.id}
    marked = session.scalars(select(FaqConsulta.mensaje_id).order_by(FaqConsulta.mensaje_id)).all()
    assert marked == [data["user_message"]["id"], data["reply"]["id"]]
    assert agent == []  # no consulta al modelo


def test_ask_in_an_existing_conversation_appends_the_pair(client, session, agent):
    faq = add_faq(session)
    conversation_id = send(client, None, "Hola").get_json()["conversation_id"]

    data = ask(client, faq.id, conversation_id).get_json()

    assert data["conversation_id"] == conversation_id
    history = client.get(f"{API}/conversations/{conversation_id}").get_json()["messages"]
    assert [(m["content"], m["faq_id"]) for m in history] == [
        ("Hola", None), ("Respuesta del agente", None),
        (faq.pregunta, faq.id), (faq.respuesta, faq.id),
    ]


@pytest.mark.parametrize("estado", ["BORRADOR", "INACTIVA"])
def test_ask_an_unpublished_faq_is_not_found_and_saves_nothing(client, session, estado):
    faq = add_faq(session, estado=estado)

    response = ask(client, faq.id)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "faq_not_found"
    assert count(session, Conversacion) == 0
    assert count(session, Mensaje) == 0


def test_ask_a_missing_faq_is_not_found(client, session):
    response = ask(client, 999)
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "faq_not_found"


def test_ask_in_a_closed_conversation_is_not_found(client, session, agent):
    faq = add_faq(session)
    conversation_id = send(client, None, "Hola").get_json()["conversation_id"]
    client.post(f"{API}/conversations/{conversation_id}/close")

    response = ask(client, faq.id, conversation_id)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "conversation_not_found"
    assert count(session, FaqConsulta) == 0


@pytest.mark.parametrize("faq_id", ["abc", "0", "-1", "99999999999"])
def test_ask_with_an_invalid_id_is_a_bad_request(client, session, faq_id):
    response = ask(client, faq_id)
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_request"


def test_ask_with_an_invalid_conversation_id_is_a_bad_request(client, session):
    faq = add_faq(session)
    response = ask(client, faq.id, "no-es-un-uuid")
    assert response.status_code == 400
    assert count(session, Mensaje) == 0


def test_ask_with_a_malformed_body_is_a_bad_request(client, session):
    # Un cuerpo roto no se toma como vacío: crearía otra conversación y partiría la del estudiante.
    faq = add_faq(session)
    response = client.post(
        f"/api/v1/chat/faqs/{faq.id}/ask", data='{"conversation_id": ', content_type="application/json"
    )
    assert response.status_code == 400
    assert count(session, Conversacion) == 0


def test_ask_without_a_body_starts_a_conversation(client, session):
    faq = add_faq(session)
    response = client.post(f"/api/v1/chat/faqs/{faq.id}/ask")
    assert response.status_code == 200
    assert count(session, Conversacion) == 1


# --- "Preguntar sobre esto" (D-026) -------------------------------------------------

def test_follow_up_with_faq_id_sends_the_faq_as_read_and_only_that_time(client, session, agent):
    faq = add_faq(session)
    conversation_id = ask(client, faq.id).get_json()["conversation_id"]
    # Lo que viaja es lo que leyó el estudiante, aunque después se edite en el backoffice.
    faq.respuesta = "Texto editado después"
    session.commit()

    first = send(client, conversation_id, "¿Y hasta cuándo?", faq_id=faq.id)
    second = send(client, conversation_id, "¿Y las mesas de examen?")

    assert first.status_code == 200 and second.status_code == 200
    assert [call["faq"] for call in agent] == [
        {"question": "¿Cuándo abre la inscripción?", "answer": "Abre el 1 de marzo."},
        None,
    ]
    # El mensaje guardado es solo el texto del estudiante, sin marca de pregunta frecuente.
    assert agent[0]["message"] == "¿Y hasta cuándo?"
    assert first.get_json()["user_message"]["faq_id"] is None


def test_follow_up_retry_keeps_the_faq_context(client, session, agent):
    faq = add_faq(session)
    conversation_id = ask(client, faq.id).get_json()["conversation_id"]

    send(client, conversation_id, "¿Y hasta cuándo?", faq_id=faq.id, retry=True)

    assert agent[0]["faq"]["question"] == faq.pregunta


def test_follow_up_with_a_faq_not_chosen_in_the_conversation_is_rejected(client, session, agent):
    chosen, other = add_faq(session), add_faq(session, "Otra pregunta")
    conversation_id = ask(client, chosen.id).get_json()["conversation_id"]
    messages_before = count(session, Mensaje)

    response = send(client, conversation_id, faq_id=other.id)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_request"
    assert count(session, Mensaje) == messages_before
    assert agent == []


def test_follow_up_with_faq_id_needs_a_conversation(client, session, agent):
    faq = add_faq(session)
    response = send(client, None, faq_id=faq.id)
    assert response.status_code == 400
    assert count(session, Conversacion) == 0


@pytest.mark.parametrize("faq_id", [True, "1", 1.5, 0, {"id": 1}])
def test_follow_up_with_an_invalid_faq_id_is_a_bad_request(client, session, agent, faq_id):
    faq = add_faq(session)
    conversation_id = ask(client, faq.id).get_json()["conversation_id"]
    response = send(client, conversation_id, faq_id=faq_id)
    assert response.status_code == 400
    assert agent == []


# --- Comando que crea las tablas ----------------------------------------------------

def test_create_faq_tables_keeps_existing_data(app, session):
    faq = add_faq(session)
    conversation = Conversacion(titulo="Existente")
    session.add(conversation)
    session.commit()

    result = app.test_cli_runner().invoke(args=["create-faq-tables"])

    assert result.exit_code == 0, result.output
    assert session.get(Faq, faq.id) is not None
    assert session.get(Conversacion, conversation.id) is not None


def test_create_faq_tables_creates_them_when_missing(app, session):
    session.execute(text("DROP TABLE faq_consultas, faqs"))
    assert not inspect(session.connection()).has_table("faqs")

    result = app.test_cli_runner().invoke(args=["create-faq-tables"])

    assert result.exit_code == 0, result.output
    tables = inspect(session.connection())
    assert tables.has_table("faqs") and tables.has_table("faq_consultas")


def test_create_faq_tables_adds_the_deleted_column_to_an_existing_table(app, session):
    # Tabla creada antes de D-027, sin la columna del borrado lógico.
    faq = add_faq(session)
    session.execute(text("ALTER TABLE faqs DROP COLUMN fecha_eliminacion"))
    session.commit()

    result = app.test_cli_runner().invoke(args=["create-faq-tables"])

    assert result.exit_code == 0, result.output
    columns = {c["name"] for c in inspect(session.connection()).get_columns("faqs")}
    assert "fecha_eliminacion" in columns
    assert session.scalar(text("SELECT pregunta FROM faqs WHERE id = :id"), {"id": faq.id}) == faq.pregunta


def test_a_deleted_one_is_never_listed_or_chosen_even_if_published(client, session):
    # El backoffice la deja inactiva al eliminarla; la API no depende de eso.
    from datetime import datetime
    faq = add_faq(session, estado="PUBLICADA")
    faq.fecha_eliminacion = datetime(2026, 12, 30)
    session.commit()

    assert client.get(f"{API}/faqs").get_json()["faqs"] == []
    assert client.post(f"{API}/faqs/{faq.id}/ask", json={}).status_code == 404
