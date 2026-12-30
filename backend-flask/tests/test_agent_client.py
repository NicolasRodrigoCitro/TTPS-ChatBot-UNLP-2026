"""Cliente de n8n contra un servidor HTTP local (sin red externa)."""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from src.core.agent_client import ask_agent
from src.core.conversation.errors import AgentTimeout, AgentUnavailable


class FakeN8n(BaseHTTPRequestHandler):
    received: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeN8n.received.append(body)
        if self.path == "/slow":
            time.sleep(1)
        status, payload = {
            "/ok": (200, json.dumps({"output": "Hola"})),
            "/slow": (200, json.dumps({"output": "tarde"})),
            "/error": (500, json.dumps({"message": "Error in workflow"})),
            "/not-json": (200, "<html>"),
            "/no-output": (200, json.dumps({"text": "Hola"})),
            "/empty-output": (200, json.dumps({"output": "  "})),
        }[self.path]
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload.encode())

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def n8n_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeN8n)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture
def config(app, monkeypatch):
    def set_config(url, timeout=90.0):
        monkeypatch.setitem(app.config, "N8N_WEBHOOK_ASK", url)
        monkeypatch.setitem(app.config, "N8N_TIMEOUT_SECONDS", timeout)
    return set_config


def test_sends_message_and_session_id(config, n8n_url):
    config(f"{n8n_url}/ok")
    FakeN8n.received.clear()

    assert ask_agent("¿Horarios?", "abc") == "Hola"
    assert FakeN8n.received == [{"message": "¿Horarios?", "sessionId": "abc"}]


def test_timeout(config, n8n_url):
    config(f"{n8n_url}/slow", timeout=0.2)
    with pytest.raises(AgentTimeout):
        ask_agent("x", "abc")


@pytest.mark.parametrize("path", ["/error", "/not-json", "/no-output", "/empty-output"])
def test_invalid_responses(config, n8n_url, path):
    config(f"{n8n_url}{path}")
    with pytest.raises(AgentUnavailable):
        ask_agent("x", "abc")


def test_connection_refused(config):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    config(f"http://127.0.0.1:{port}/webhook")
    with pytest.raises(AgentUnavailable):
        ask_agent("x", "abc")


def test_malformed_webhook_url(config):
    config("http://[no-es-una-url")
    with pytest.raises(AgentUnavailable):
        ask_agent("x", "abc")


def test_missing_webhook_url(config):
    config("")
    with pytest.raises(AgentUnavailable):
        ask_agent("x", "abc")


def test_sends_faq_apart_from_the_message_only_when_given(config, n8n_url):
    # D-026: el contexto de la pregunta frecuente va en un campo aparte, no en `message`.
    config(f"{n8n_url}/ok")
    FakeN8n.received.clear()
    faq = {"question": "¿Cuándo abre la inscripción?", "answer": "Abre el 1 de marzo."}

    ask_agent("¿Y hasta cuándo?", "abc", faq=faq)
    ask_agent("Otra consulta", "abc")

    assert FakeN8n.received == [
        {"message": "¿Y hasta cuándo?", "sessionId": "abc", "faq": faq},
        {"message": "Otra consulta", "sessionId": "abc"},
    ]


def test_sends_faq_draft_only_when_asked(config, n8n_url):
    # US #22: la respuesta propuesta se pide lista para publicar.
    config(f"{n8n_url}/ok")
    FakeN8n.received.clear()

    ask_agent("¿Finales de Objetos 1?", "abc", faq_draft=True)
    ask_agent("Otra consulta", "abc")

    assert FakeN8n.received == [
        {"message": "¿Finales de Objetos 1?", "sessionId": "abc", "faq_draft": True},
        {"message": "Otra consulta", "sessionId": "abc"},
    ]
