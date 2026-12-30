"""Sugerencias de preguntas frecuentes (US #22, context/specs/faq.md)."""

import uuid
from datetime import datetime

import pytest
import requests
from sqlalchemy import select

from src.core.config_service import set_config
from src.core.conversation.conversation import Conversacion
from src.core.conversation.errors import AgentTimeout, AgentUnavailable
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta
from src.core.faq import suggestions
from src.core.faq.faq import Faq, FaqConsulta
from src.web.controllers import faq_suggestion_controller
from tests.test_faq_backoffice import admin, flashes  # noqa: F401

# Fecha dentro del rango que se pide en los tests (UTC; 2026-12-10 12:00 en Argentina).
INSIDE = datetime(2026, 12, 10, 15, 0)
RANGE = {"desde": "2026-12-01", "hasta": "2026-12-15"}

TOPICS = {"inscrip": [1.0, 0.0, 0.0], "final": [0.0, 1.0, 0.0], "biblioteca": [0.0, 0.0, 1.0]}


def fake_embed(texts):
    """Embeddings falsos: mismo tema → mismo vector; sin tema, uno distinto por texto."""
    vectors = []
    for text in texts:
        topic = next((v for k, v in TOPICS.items() if k in text.lower()), None)
        vectors.append(topic or [0.1, 0.1, 0.1 + len(vectors)])
    return vectors


@pytest.fixture
def embeddings(monkeypatch):
    calls = []

    def fake(texts):
        calls.append(list(texts))
        return fake_embed(texts)

    monkeypatch.setattr(suggestions, "embed_for_clustering", fake)
    return calls


@pytest.fixture
def enabled(session):
    set_config(suggestions.ENABLED_KEY, "true")


@pytest.fixture
def agent(monkeypatch):
    calls = []

    def fake(message, session_id, faq=None, faq_draft=False):
        calls.append((message, session_id, faq, faq_draft))
        return "Se hace en **SIU Guaraní**."

    monkeypatch.setattr(faq_suggestion_controller.agent_client, "ask_agent", fake)
    return calls


def query(session, text, when=INSIDE, conversation=None):
    conversation = conversation or Conversacion(titulo="Prueba")
    session.add(conversation)
    session.flush()
    message = Mensaje(conversacion_id=conversation.id, autor="USUARIO", contenido=text, fecha_hora=when)
    session.add(message)
    session.commit()
    return message


# --- Filtros ----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text, reason",
    [
        ("hola", "corta"),
        ("   ¿final?    ", "corta"),
        ("Mi correo es ana.perez@gmail.com, ¿me escriben?", "datos personales"),
        ("Mi DNI es 40.123.456 y no puedo entrar", "datos personales"),
        ("Mi documento 40123456, ¿lo ven?", "datos personales"),
        ("Llamenme al 221 555-1234 por favor", "datos personales"),
        ("Mi celular es +54 221 4555 1234", "datos personales"),
        ("Llamar al 4555-1234 de la facultad", "datos personales"),
        ("Mi legajo es 12345/6, ¿estoy inscripto?", "datos personales"),
        ("¿Qué pasa con el legajo n° 4455?", "datos personales"),
        ("Esta materia es una MIERDA, ¿cuándo es el final?", "malas palabras"),
        ("¿Por qué son tan pelotudos con las fechas?", "malas palabras"),
    ],
)
def test_excluded_queries(text, reason):
    assert suggestions.exclusion_reason(text) == reason


@pytest.mark.parametrize(
    "text",
    [
        "¿Cuándo es la inscripción a cursadas?",
        "¿Qué días hay mesa de final en 2026?",
        "¿Dónde queda el aula 5 del edificio?",
        "¿El 15/03/2026 hay clases?",
        "¿El 2026-03-15 hay clases?",
        "¿Hay clases el 15.03.2026?",
        "¿La cuota cuesta $ 1.500.000?",
        "Plan 2015 2023, ¿qué diferencias hay?",
        "¿Dónde está el aula 10 11 12 13?",
        "¿Qué dice la resolución 1234/5?",
        "¿Quién da Programación 1 este año?",
    ],
)
def test_valid_queries_are_kept(text):
    assert suggestions.exclusion_reason(text) is None


# --- Agrupado ---------------------------------------------------------------------------

def conv():
    return uuid.uuid4()


def test_groups_need_the_minimum_of_distinct_conversations():
    same = conv()
    queries = [
        ("¿Cuándo es la inscripción?", conv()),
        ("¿Cómo hago la inscripción a cursadas?", conv()),
        ("inscripción a materias, ¿cuándo abre?", conv()),
        ("¿Cuándo es el final de Análisis?", same),
        ("¿Y el final de Álgebra?", same),
        ("Otra pregunta del final", same),  # tres consultas, una sola conversación
    ]
    result = suggestions.group_queries(queries, fake_embed, threshold=0.8, min_conversations=3)

    assert [g.conversations for g in result.groups] == [3]
    assert "inscripción" in result.groups[0].representative
    assert len(result.groups[0].examples) == 2
    assert result.considered == 6


def test_identical_queries_are_embedded_once_and_the_most_repeated_represents_the_group():
    calls = []

    def embed(texts):
        calls.append(texts)
        return fake_embed(texts)

    queries = [("¿Cuándo es la inscripción?", conv()) for _ in range(3)] + [("Inscripción: ¿hasta cuándo?", conv())]
    result = suggestions.group_queries(queries, embed, threshold=0.8, min_conversations=3)

    assert calls == [["¿Cuándo es la inscripción?", "Inscripción: ¿hasta cuándo?"]]
    assert result.groups[0].representative == "¿Cuándo es la inscripción?"
    assert result.groups[0].conversations == 4
    assert result.groups[0].examples == ["Inscripción: ¿hasta cuándo?"]


def test_fewer_vectors_than_texts_is_an_error():
    with pytest.raises(ValueError):
        suggestions.group_queries([("¿Cuándo es la inscripción?", conv()), ("¿Y el final?", conv())],
                                  lambda texts: [[1.0, 0.0]], threshold=0.8, min_conversations=1)


def test_examples_are_at_most_five():
    queries = [(f"Inscripción variante número {i}", conv()) for i in range(8)]
    result = suggestions.group_queries(queries, fake_embed, threshold=0.8, min_conversations=3)
    assert len(result.groups[0].examples) == 5


def test_groups_are_sorted_by_conversations_and_excluded_are_counted():
    queries = [("Horario de la biblioteca, ¿cuál es?", conv()) for _ in range(3)]
    queries += [("¿Cuándo es la inscripción?", conv()) for _ in range(4)]
    queries += [("hola", conv()), ("mi mail es a@b.com, ayuda", conv())]
    result = suggestions.group_queries(queries, fake_embed, threshold=0.8, min_conversations=3)

    assert [g.conversations for g in result.groups] == [4, 3]
    assert result.excluded == {"corta": 1, "datos personales": 1}
    assert result.considered == 7


def test_no_queries_means_no_embedding_call():
    def embed(texts):
        raise AssertionError("no debería pedir embeddings")

    result = suggestions.group_queries([("hola", conv())], embed, threshold=0.8, min_conversations=3)
    assert result.groups == [] and result.excluded == {"corta": 1}


def test_candidates_are_student_queries_in_range_without_faq_ones(session):
    inside = query(session, "¿Cuándo es la inscripción?")
    query(session, "Fuera del rango por antes", when=datetime(2026, 11, 30, 12))
    # 2026-12-16 02:59 UTC es 2026-12-15 23:59 en Argentina: entra; 03:00 ya es el 16.
    late = query(session, "Último minuto del 15", when=datetime(2026, 12, 16, 2, 59))
    query(session, "Ya es el 16 en Argentina", when=datetime(2026, 12, 16, 3, 0))
    state = EstadoRespuesta(nombre="OK")
    session.add(state)
    session.flush()
    bot = Mensaje(conversacion_id=inside.conversacion_id, autor="BOT", contenido="Respuesta del bot en rango",
                  fecha_hora=INSIDE, estado_respuesta_id=state.id)
    from_faq = query(session, "¿Cuándo abre la inscripción? (elegida)")
    faq = Faq(pregunta="P", respuesta="R")
    session.add_all([bot, faq])
    session.flush()
    session.add(FaqConsulta(mensaje_id=from_faq.id, faq_id=faq.id))
    session.commit()

    start = faq_suggestion_controller._utc_start(datetime(2026, 12, 1).date())
    end = faq_suggestion_controller._utc_start(datetime(2026, 12, 16).date())
    texts = {text for text, _ in suggestions.candidate_queries(start, end)}

    assert texts == {inside.contenido, late.contenido}


# --- Interruptor --------------------------------------------------------------------------

def test_disabled_by_default_the_page_cannot_generate(client, session, admin, embeddings):
    html = client.get("/faq/suggestions/", query_string=RANGE).get_data(as_text=True)

    assert "Las sugerencias están desactivadas." in html
    assert "Pedir sugerencias" not in html
    assert embeddings == []


def test_disabled_propose_does_not_call_the_agent(client, session, admin, agent):
    response = client.post("/faq/suggestions/propose", data={"pregunta": "¿Cuándo es la inscripción?"})
    assert response.status_code == 302
    assert agent == [] and session.scalars(select(Faq)).all() == []
    assert "Las sugerencias de preguntas frecuentes están desactivadas." in flashes(client)


def test_toggle_on_the_pause_page_and_visible_in_status(client, session, admin, monkeypatch):
    from src.web.controllers import status_controller
    monkeypatch.setattr(status_controller, "get_system_status", lambda: [])

    pause = client.get("/system/pause").get_data(as_text=True)
    assert 'action="/faq/suggestions/settings"' in pause and "Desactivadas" in pause
    assert "Desactivadas" in client.get("/status/").get_data(as_text=True)

    client.post("/faq/suggestions/settings", data={"enabled": "on"})
    assert suggestions.suggestions_enabled()
    assert "Activadas" in client.get("/status/").get_data(as_text=True)

    client.post("/faq/suggestions/settings", data={})
    assert not suggestions.suggestions_enabled()


@pytest.mark.parametrize("method, path", [("get", "/faq/suggestions/"), ("post", "/faq/suggestions/propose"),
                                          ("post", "/faq/suggestions/settings")])
def test_routes_require_login(client, session, method, path):
    response = getattr(client, method)(path, data={"pregunta": "x", "enabled": "on"})
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    assert not suggestions.suggestions_enabled()


# --- Página -------------------------------------------------------------------------------

def test_page_shows_the_groups_with_count_and_examples(client, session, admin, enabled, embeddings):
    for text in ["¿Cuándo es la inscripción?", "¿Cuándo es la inscripción?", "Inscripción a cursadas, ¿fecha?"]:
        query(session, text)
    query(session, "hola")

    html = client.get("/faq/suggestions/", query_string=RANGE).get_data(as_text=True)

    assert ">3 conversaciones<" in html
    assert "¿Cuándo es la inscripción?" in html and "Inscripción a cursadas, ¿fecha?" in html
    assert "Se analizaron <strong>3</strong> consultas" in html and "1 por corta" in html
    assert 'action="/faq/suggestions/propose"' in html
    assert session.scalars(select(Faq)).all() == []


def test_acceptance_scenario_three_similar_one_email_one_from_a_faq(client, session, admin, enabled, embeddings):
    # Criterio de specs/faq.md: 3 parecidas + 1 con correo + 1 desde una pregunta frecuente → grupo de 3.
    for text in ["¿Cuándo es la inscripción?", "¿Hasta cuándo hay inscripción?", "Inscripción a cursadas, ¿fecha?"]:
        query(session, text)
    query(session, "Inscripción: escríbanme a ana@example.com")
    faq = Faq(pregunta="¿Cuándo abre la inscripción?", respuesta="R")
    session.add(faq)
    session.flush()
    chosen = query(session, "¿Cuándo abre la inscripción?")
    session.add(FaqConsulta(mensaje_id=chosen.id, faq_id=faq.id))
    session.commit()

    html = client.get("/faq/suggestions/", query_string=RANGE).get_data(as_text=True)

    assert html.count(">3 conversaciones<") == 1
    assert "ana@example.com" not in html and "¿Cuándo abre la inscripción?" not in html
    assert "1 por datos personales" in html


def test_a_propose_error_never_redirects_elsewhere(client, session, admin, enabled, agent):
    response = client.post("/faq/suggestions/propose", data={"pregunta": ""},
                           headers={"Referer": "https://evil.example/x"})
    assert response.headers["Location"].endswith("/faq/suggestions/")


def test_without_frequent_groups_it_says_so_and_creates_nothing(client, session, admin, enabled, embeddings):
    query(session, "¿Cuándo es la inscripción?")
    html = client.get("/faq/suggestions/", query_string=RANGE).get_data(as_text=True)
    assert "No hay grupos que reúnan al menos 3 conversaciones en ese rango." in html
    assert session.scalars(select(Faq)).all() == []


def test_without_range_it_only_shows_the_form(client, session, admin, enabled, embeddings):
    html = client.get("/faq/suggestions/").get_data(as_text=True)
    assert "Pedir sugerencias" in html and embeddings == []


@pytest.mark.parametrize("args", [{"desde": "2026-12-15", "hasta": "2026-12-01"}, {"desde": "x", "hasta": "2026-12-01"},
                                  {"desde": "2026-12-01", "hasta": "9999-12-31"}, {"desde": "0001-01-01", "hasta": "2026-12-01"}])
def test_invalid_range_is_rejected(client, session, admin, enabled, embeddings, args):
    response = client.get("/faq/suggestions/", query_string=args)
    assert response.status_code == 200 and embeddings == []
    assert any(m in response.get_data(as_text=True) for m in ("posterior", "Elige las dos fechas", "entre los años"))


def test_embeddings_down_shows_a_warning(client, session, admin, enabled, monkeypatch):
    def down(texts):
        raise requests.ConnectionError("sin Ollama")

    monkeypatch.setattr(suggestions, "embed_for_clustering", down)
    query(session, "¿Cuándo es la inscripción?")
    html = client.get("/faq/suggestions/", query_string=RANGE).get_data(as_text=True)
    assert "el servicio de embeddings (Ollama) no responde" in html


def test_texts_are_escaped(client, session, admin, enabled, embeddings):
    for _ in range(3):
        query(session, "<script>inscripción()</script> ¿cuándo?")
    html = client.get("/faq/suggestions/", query_string=RANGE).get_data(as_text=True)
    assert "<script>inscripción()</script>" not in html and "&lt;script&gt;" in html


# --- Respuesta propuesta ------------------------------------------------------------------

def test_propose_creates_an_inactive_suggested_faq_with_a_new_session(client, session, admin, enabled, agent):
    response = client.post("/faq/suggestions/propose", data={"pregunta": "  ¿Cómo me inscribo?  "})

    faq = session.scalars(select(Faq)).one()
    assert (faq.pregunta, faq.respuesta, faq.estado, faq.origen) == (
        "¿Cómo me inscribo?", "Se hace en **SIU Guaraní**.", "INACTIVA", "SUGERIDA")
    assert response.headers["Location"].endswith(f"/faq/{faq.id}/edit")
    message, session_id, faq_context, faq_draft = agent[0]
    assert message == "¿Cómo me inscribo?" and faq_context is None and faq_draft is True
    uuid.UUID(session_id)
    client.post("/faq/suggestions/propose", data={"pregunta": "¿Cómo me inscribo?"})
    assert agent[1][1] != session_id
    assert client.get("/api/v1/chat/faqs").get_json()["faqs"] == []


@pytest.mark.parametrize("error", [AgentTimeout("lento"), AgentUnavailable("caído")])
def test_agent_failure_offers_the_form_to_write_it_by_hand(client, session, admin, enabled, monkeypatch, error):
    def fail(message, session_id, faq=None, faq_draft=False):
        raise error

    monkeypatch.setattr(faq_suggestion_controller.agent_client, "ask_agent", fail)
    response = client.post("/faq/suggestions/propose", data={"pregunta": "¿Cómo me inscribo?"})
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "El agente no respondió" in html and "Puedes escribirla a mano" in html
    assert 'value="¿Cómo me inscribo?"' in html and 'name="origen" value="SUGERIDA"' in html
    assert session.scalars(select(Faq)).all() == []

    client.post("/faq/create", data={"pregunta": "¿Cómo me inscribo?", "respuesta": "A mano.", "origen": "SUGERIDA"})
    assert session.scalars(select(Faq)).one().origen == "SUGERIDA"


def test_a_too_long_answer_goes_to_the_form_to_shorten_it(client, session, admin, enabled, monkeypatch):
    monkeypatch.setattr(faq_suggestion_controller.agent_client, "ask_agent", lambda *a, **k: "x" * 1200)
    html = client.post("/faq/suggestions/propose", data={"pregunta": "¿Cómo me inscribo?"}).get_data(as_text=True)
    assert "tiene 1200 caracteres y el máximo es 1000" in html and "x" * 1200 in html
    assert session.scalars(select(Faq)).all() == []


@pytest.mark.parametrize("question", ["", "   ", "P" * 201])
def test_propose_validates_the_question(client, session, admin, enabled, agent, question):
    client.post("/faq/suggestions/propose", data={"pregunta": question})
    assert agent == []
    assert any("La pregunta es obligatoria" in m for m in flashes(client))


def test_origin_cannot_be_forced_to_something_else(client, session, admin):
    client.post("/faq/create", data={"pregunta": "P", "respuesta": "R", "origen": "OTRA"})
    assert session.scalars(select(Faq)).one().origen == "MANUAL"
