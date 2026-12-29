"""API de chat (context/specs/backend-api-chat.md): un caso por criterio de aceptación."""

import uuid

import pytest
from sqlalchemy import func, select

from src.core.conversation import chat_service
from src.core.conversation.conversation import Conversacion
from src.core.conversation.errors import AgentTimeout, AgentUnavailable
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta

API = "/api/v1/chat"
FRONTEND = "http://localhost:4200"


@pytest.fixture(autouse=True)
def _states(session):
    session.add_all([EstadoRespuesta(nombre=n) for n in ("OK", "TIMEOUT", "SIN_INFO", "ERROR_API")])
    session.commit()


@pytest.fixture(autouse=True)
def _fresh_registry(monkeypatch):
    monkeypatch.setattr(chat_service, "registry", chat_service.RequestRegistry())


@pytest.fixture
def agent(monkeypatch):
    """Reemplaza a n8n. `agent.reply` puede ser un texto, una excepción o una función."""

    class FakeAgent:
        reply = "Respuesta del agente"
        calls: list = []

        def __call__(self, message, session_id, faq=None):
            call = {"message": message, "sessionId": session_id}
            if faq is not None:
                call["faq"] = faq
            self.calls.append(call)
            if isinstance(self.reply, Exception):
                raise self.reply
            if callable(self.reply):
                return self.reply(message, session_id)
            return self.reply

    fake = FakeAgent()
    fake.calls = []
    monkeypatch.setattr(chat_service.agent_client, "ask_agent", fake)
    return fake


def send(client, message="¿Cuándo abre la inscripción?", conversation_id=None, **extra):
    body = {"message": message, "conversation_id": conversation_id,
            "request_id": str(uuid.uuid4()), **extra}
    return client.post(f"{API}/messages", json=body)


def messages_of(session, conversation_id):
    return list(session.scalars(
        select(Mensaje).where(Mensaje.conversacion_id == uuid.UUID(conversation_id))
        .order_by(Mensaje.id)
    ))


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


# --- Enviar ----------------------------------------------------------------------

def test_first_message_creates_conversation(client, session, agent):
    texto = "  ¿Cuándo abre la inscripción a cursadas del segundo semestre de 2027?  "
    response = send(client, texto)

    assert response.status_code == 200
    data = response.get_json()
    conversation = session.get(Conversacion, uuid.UUID(data["conversation_id"]))
    assert conversation.titulo == texto.strip()[:50]
    autores = [(m.autor, m.estado_respuesta and m.estado_respuesta.nombre)
               for m in messages_of(session, data["conversation_id"])]
    assert autores == [("USUARIO", None), ("BOT", "OK")]
    assert data["user_message"]["content"] == texto.strip()
    assert data["user_message"]["author"] == "user"
    assert data["reply"] == {**data["reply"], "author": "assistant",
                             "content": "Respuesta del agente", "status": "ok"}
    assert data["reply"]["created_at"].endswith("+00:00")
    assert agent.calls == [{"message": texto.strip(), "sessionId": data["conversation_id"]}]


def test_message_in_existing_conversation(client, session, agent):
    conversation_id = send(client).get_json()["conversation_id"]
    before = session.get(Conversacion, uuid.UUID(conversation_id)).fecha_ultima_interaccion

    response = send(client, "Otra consulta", conversation_id)

    assert response.status_code == 200
    assert response.get_json()["conversation_id"] == conversation_id
    assert len(messages_of(session, conversation_id)) == 4
    session.expire_all()
    assert session.get(Conversacion, uuid.UUID(conversation_id)).fecha_ultima_interaccion > before
    assert count(session, Conversacion) == 1


@pytest.mark.parametrize("message, code", [
    ("", "invalid_message"),
    ("   \n ", "invalid_message"),
    ("x" * 1001, "invalid_message"),
    (123, "invalid_request"),
    (None, "invalid_request"),
])
def test_invalid_message_saves_nothing(client, session, agent, message, code):
    response = send(client, message)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == code
    assert count(session, Conversacion) == 0
    assert agent.calls == []


def test_message_of_1000_characters_is_accepted(client, agent):
    assert send(client, "x" * 1000).status_code == 200


def test_body_must_be_a_json_object(client, session, agent):
    for kwargs in ({"data": "no es json", "content_type": "application/json"}, {"json": ["lista"]}):
        response = client.post(f"{API}/messages", **kwargs)
        assert response.status_code == 400
        assert response.get_json()["error"]["code"] == "invalid_request"
    assert count(session, Conversacion) == 0


@pytest.mark.parametrize("extra", [
    {"conversation_id": "no-es-un-uuid"},
    {"request_id": "no-es-un-uuid"},
    {"request_id": None},
    {"retry": "si"},
])
def test_invalid_fields(client, session, agent, extra):
    response = send(client, **extra)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_request"
    assert count(session, Mensaje) == 0


def test_unknown_conversation_saves_nothing(client, session, agent):
    response = send(client, conversation_id=str(uuid.uuid4()))

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "conversation_not_found"
    assert count(session, Mensaje) == 0
    assert agent.calls == []


@pytest.mark.parametrize("error, status, code, state, status_out", [
    (AgentTimeout("demora"), 504, "agent_timeout", "TIMEOUT", "timeout"),
    (AgentUnavailable("caído"), 502, "agent_unavailable", "ERROR_API", "agent_error"),
])
def test_agent_failure_keeps_user_message(client, session, agent, error, status, code, state,
                                          status_out):
    agent.reply = error
    response = send(client)

    assert response.status_code == status
    data = response.get_json()
    assert data["error"]["code"] == code
    stored = messages_of(session, data["conversation_id"])
    assert [(m.autor, m.estado_respuesta and m.estado_respuesta.nombre) for m in stored] == [
        ("USUARIO", None), ("BOT", state)]
    history = client.get(f"{API}/conversations/{data['conversation_id']}").get_json()
    assert history["messages"][1]["status"] == status_out


def test_unexpected_error_is_json_500_and_keeps_conversation_id(client, session, agent):
    agent.reply = RuntimeError("falla imprevista")
    response = send(client)

    assert response.status_code == 500
    data = response.get_json()
    assert data["error"] == {"code": "internal_error", "message": "error interno"}
    assert [m.autor for m in messages_of(session, data["conversation_id"])] == ["USUARIO"]


def test_agent_error_details_are_not_exposed(client, agent):
    agent.reply = AgentUnavailable("sin conexión con n8n: [Errno 111] Connection refused")
    response = send(client)

    assert response.get_json()["error"]["message"] == "el agente no está disponible"


def test_no_open_transaction_while_waiting_for_agent(client, agent):
    from src.core.database import db
    seen = {}

    def check(message, session_id):
        seen["in_transaction"] = db.session.in_transaction()
        return "ok"

    agent.reply = check
    send(client)
    assert seen == {"in_transaction": False}


def test_body_too_large(client, session, agent):
    response = client.post(f"{API}/messages", data="x" * (17 * 1024),
                           content_type="application/json", headers={"Origin": FRONTEND})

    assert response.status_code == 413
    assert response.get_json()["error"]["code"] == "invalid_request"
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND
    assert count(session, Conversacion) == 0


# --- Reintentar (D-008) ------------------------------------------------------------

def test_retry_does_not_duplicate_user_message(client, session, agent):
    agent.reply = AgentTimeout("demora")
    conversation_id = send(client, "Hola").get_json()["conversation_id"]

    agent.reply = "Ahora sí"
    response = send(client, "Hola", conversation_id, retry=True)

    assert response.status_code == 200
    stored = [(m.autor, m.contenido) for m in messages_of(session, conversation_id)]
    assert stored == [("USUARIO", "Hola"), ("BOT", chat_service.TEXT_TIMEOUT), ("BOT", "Ahora sí")]
    assert response.get_json()["user_message"]["id"] == messages_of(session, conversation_id)[0].id


@pytest.mark.parametrize("text, retry", [("Hola", False), ("Otra cosa", True)])
def test_retry_false_or_other_text_saves_again(client, session, agent, text, retry):
    agent.reply = AgentTimeout("demora")
    conversation_id = send(client, "Hola").get_json()["conversation_id"]

    agent.reply = "Ahora sí"
    send(client, text, conversation_id, retry=retry)

    autores = [m.autor for m in messages_of(session, conversation_id)]
    assert autores == ["USUARIO", "BOT", "USUARIO", "BOT"]


def test_retry_after_answered_message_saves_again(client, session, agent):
    conversation_id = send(client, "Hola").get_json()["conversation_id"]
    send(client, "Hola", conversation_id, retry=True)

    assert [m.autor for m in messages_of(session, conversation_id)] == [
        "USUARIO", "BOT", "USUARIO", "BOT"]


# --- Cancelar ----------------------------------------------------------------------

def test_cancel_while_waiting_for_agent(client, session, agent):
    request_id = str(uuid.uuid4())
    seen = {}

    def cancel_during_call(message, session_id):
        seen["conversation_id"] = chat_service.cancel_request(uuid.UUID(request_id))
        return "Respuesta que se descarta"

    agent.reply = cancel_during_call
    response = client.post(f"{API}/messages", json={"message": "Hola", "request_id": request_id})

    assert response.status_code == 409
    data = response.get_json()
    assert data["error"]["code"] == "request_cancelled"
    assert str(seen["conversation_id"]) == data["conversation_id"]
    assert [m.autor for m in messages_of(session, data["conversation_id"])] == ["USUARIO"]


def test_cancel_endpoint_during_first_message(client, session, agent):
    """El cancel llega por HTTP mientras la primera consulta espera al agente."""
    request_id = str(uuid.uuid4())
    seen = {}

    def cancel_via_http(message, session_id):
        seen["cancel"] = client.post(f"{API}/requests/{request_id}/cancel").get_json()
        return "Respuesta que se descarta"

    agent.reply = cancel_via_http
    response = client.post(f"{API}/messages", json={"message": "Hola", "request_id": request_id})

    assert response.status_code == 409
    assert seen["cancel"] == {"conversation_id": response.get_json()["conversation_id"]}


def test_request_is_registered_before_saving(client, monkeypatch, agent):
    """Un cancel que llega apenas se guarda la conversación ya conoce su ID."""
    from src.core.database import db
    request_id = uuid.uuid4()
    original_commit = db.session.commit
    seen = []

    def commit_and_check():
        seen.append(chat_service.registry.cancel(request_id))
        original_commit()

    monkeypatch.setattr(db.session, "commit", commit_and_check)
    response = client.post(f"{API}/messages", json={"message": "Hola", "request_id": str(request_id)})

    assert seen and seen[0] is not None
    assert response.get_json()["conversation_id"] == str(seen[0])


def test_cancel_before_send_discards_reply(client, session, agent):
    request_id = str(uuid.uuid4())

    response = client.post(f"{API}/requests/{request_id}/cancel")
    assert response.status_code == 200
    assert response.get_json() == {"conversation_id": None}

    response = client.post(f"{API}/messages", json={"message": "Hola", "request_id": request_id})
    assert response.status_code == 409
    assert [m.autor for m in messages_of(session, response.get_json()["conversation_id"])] == [
        "USUARIO"]
    assert agent.calls == []


def test_cancel_with_invalid_id(client):
    response = client.post(f"{API}/requests/xyz/cancel")
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_request"


def test_cancelled_registry_is_capped():
    registry = chat_service.RequestRegistry(max_cancelled=3)
    ids = [uuid.uuid4() for _ in range(5)]
    for request_id in ids:
        registry.cancel(request_id)

    assert [registry.is_cancelled(i) for i in ids] == [False, False, True, True, True]


def test_cancelled_requests_expire():
    registry = chat_service.RequestRegistry(cancelled_ttl_seconds=0)
    request_id = uuid.uuid4()
    registry.cancel(request_id)
    assert not registry.is_cancelled(request_id)


def test_cancel_in_flight_lasts_until_request_finishes():
    """n8n puede tardar más que el vencimiento: la cancelación de una consulta en curso
    no vence ni se descarta por el tope."""
    registry = chat_service.RequestRegistry(cancelled_ttl_seconds=0, max_cancelled=1)
    request_id, conversation_id = uuid.uuid4(), uuid.uuid4()
    registry.start(request_id, conversation_id)

    assert registry.cancel(request_id) == conversation_id
    registry.cancel(uuid.uuid4())
    assert registry.is_cancelled(request_id)

    registry.finish(request_id)
    assert not registry.is_cancelled(request_id)


def test_late_reply_of_cancelled_request_is_discarded(client, session, agent, monkeypatch):
    """La respuesta llega después del vencimiento de la cancelación (US #14)."""
    monkeypatch.setattr(chat_service, "registry",
                        chat_service.RequestRegistry(cancelled_ttl_seconds=0))
    request_id = str(uuid.uuid4())

    def cancel_via_http(message, session_id):
        client.post(f"{API}/requests/{request_id}/cancel")
        return "Respuesta tardía que se descarta"

    agent.reply = cancel_via_http
    response = client.post(f"{API}/messages", json={"message": "Hola", "request_id": request_id})

    assert response.status_code == 409
    assert [m.autor for m in messages_of(session, response.get_json()["conversation_id"])] == [
        "USUARIO"]


# --- Recuperar ---------------------------------------------------------------------

def test_get_conversation_in_order(client, agent):
    conversation_id = send(client, "Primera").get_json()["conversation_id"]
    send(client, "Segunda", conversation_id)

    response = client.get(f"{API}/conversations/{conversation_id}")

    assert response.status_code == 200
    data = response.get_json()
    assert data["conversation_id"] == conversation_id
    assert [(m["author"], m["content"], m["status"]) for m in data["messages"]] == [
        ("user", "Primera", None), ("assistant", "Respuesta del agente", "ok"),
        ("user", "Segunda", None), ("assistant", "Respuesta del agente", "ok"),
    ]
    assert all(m["created_at"].endswith("+00:00") for m in data["messages"])


def test_get_orders_by_date_then_id(client, session):
    conversation = Conversacion(titulo="Empate")
    session.add(conversation)
    session.flush()
    from datetime import datetime
    same_time = datetime(2026, 12, 17, 20, 0, 0)
    session.add_all([
        Mensaje(conversacion_id=conversation.id, autor="USUARIO", contenido=str(i), fecha_hora=t)
        for i, t in [(1, same_time), (2, datetime(2026, 12, 17, 19, 0)), (3, same_time)]
    ])
    session.commit()

    data = client.get(f"{API}/conversations/{conversation.id}").get_json()

    assert [m["content"] for m in data["messages"]] == ["2", "1", "3"]


def test_get_unknown_or_invalid_conversation(client):
    response = client.get(f"{API}/conversations/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "conversation_not_found"

    response = client.get(f"{API}/conversations/no-es-un-uuid")
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_request"


# --- Cerrar (baja lógica, D-009) ---------------------------------------------------

def test_close_marks_conversation_inactive_and_is_idempotent(client, session, agent):
    conversation_id = send(client).get_json()["conversation_id"]

    for _ in range(2):
        response = client.post(f"{API}/conversations/{conversation_id}/close")
        assert response.status_code == 200
        assert response.get_json() == {"conversation_id": conversation_id}

    session.expire_all()
    conversation = session.get(Conversacion, uuid.UUID(conversation_id))
    assert conversation.activa is False
    assert len(messages_of(session, conversation_id)) == 2  # no se borra nada


def test_close_unknown_or_invalid_conversation(client):
    response = client.post(f"{API}/conversations/{uuid.uuid4()}/close")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "conversation_not_found"

    response = client.post(f"{API}/conversations/no-es-un-uuid/close")
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_request"


def test_inactive_conversation_is_not_found_for_the_public_api(client, session, agent):
    conversation_id = send(client).get_json()["conversation_id"]
    client.post(f"{API}/conversations/{conversation_id}/close")

    response = client.get(f"{API}/conversations/{conversation_id}")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "conversation_not_found"

    response = send(client, "Otra", conversation_id, retry=True)
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "conversation_not_found"
    assert len(messages_of(session, conversation_id)) == 2


def test_close_preflight_and_cors(client, agent):
    conversation_id = send(client).get_json()["conversation_id"]
    preflight = client.options(f"{API}/conversations/{conversation_id}/close",
                               headers={"Origin": FRONTEND,
                                        "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 204
    assert preflight.headers["Access-Control-Allow-Origin"] == FRONTEND

    response = client.post(f"{API}/conversations/{conversation_id}/close",
                           headers={"Origin": FRONTEND})
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND


# --- CORS y errores HTTP -------------------------------------------------------------

def test_preflight_from_frontend(client):
    response = client.options(f"{API}/messages", headers={
        "Origin": FRONTEND, "Access-Control-Request-Method": "POST"})

    assert response.status_code == 204
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND
    assert response.headers["Access-Control-Allow-Methods"] == "GET, POST, OPTIONS"
    assert response.headers["Access-Control-Allow-Headers"] == "Content-Type"
    assert response.headers["Access-Control-Max-Age"] == "600"
    assert "Origin" in response.headers["Vary"]
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_cors_on_responses_only_for_allowed_origin(client, agent):
    allowed = send_with_origin(client, FRONTEND)
    other = send_with_origin(client, "http://evil.example")

    assert allowed.headers["Access-Control-Allow-Origin"] == FRONTEND
    assert "Access-Control-Allow-Origin" not in other.headers


def send_with_origin(client, origin):
    return client.post(f"{API}/messages", headers={"Origin": origin},
                       json={"message": "Hola", "request_id": str(uuid.uuid4())})


def test_error_responses_also_have_cors(client):
    response = client.get(f"{API}/conversations/{uuid.uuid4()}", headers={"Origin": FRONTEND})
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND


def test_backoffice_has_no_cors(client):
    response = client.get("/auth/login", headers={"Origin": FRONTEND})
    assert "Access-Control-Allow-Origin" not in response.headers


def test_http_errors_are_json(client):
    not_found = client.get(f"{API}/no-existe", headers={"Origin": FRONTEND})
    assert not_found.status_code == 404
    assert not_found.get_json()["error"]["code"] == "invalid_request"
    assert not_found.headers["Access-Control-Allow-Origin"] == FRONTEND

    not_allowed = client.get(f"{API}/messages")
    assert not_allowed.status_code == 405
    assert not_allowed.get_json()["error"]["code"] == "invalid_request"


def test_http_errors_outside_api_are_unchanged(client):
    response = client.get("/no-existe")
    assert response.status_code == 404
    assert not response.is_json
