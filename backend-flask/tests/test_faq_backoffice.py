"""Backoffice de preguntas frecuentes (US #19, context/specs/faq.md)."""

import pytest
from sqlalchemy import func, select

from src.core.auth.user import User
from src.core.faq.faq import Faq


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


def add_faq(session, pregunta="¿Cuándo es la inscripción?", estado="BORRADOR", orden=0):
    faq = Faq(pregunta=pregunta, respuesta="Del 2 al 10 de marzo.", estado=estado, orden=orden)
    session.add(faq)
    session.commit()
    return faq


def flashes(client):
    with client.session_transaction() as s:
        return [message for _, message in s.get("_flashes", [])]


def faq_count(session):
    return session.scalar(select(func.count()).select_from(Faq))


# --- Login ----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "method, path",
    [
        ("get", "/faq/"),
        ("get", "/faq/create"),
        ("post", "/faq/create"),
        ("get", "/faq/{id}/edit"),
        ("post", "/faq/{id}/edit"),
        ("post", "/faq/{id}/publish"),
        ("post", "/faq/{id}/deactivate"),
    ],
)
def test_every_route_requires_login(client, session, method, path):
    faq = add_faq(session)
    response = getattr(client, method)(path.format(id=faq.id), data={"pregunta": "x", "respuesta": "y"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    session.refresh(faq)
    assert (faq.pregunta, faq.estado) == ("¿Cuándo es la inscripción?", "BORRADOR")
    assert faq_count(session) == 1


# --- Listado ----------------------------------------------------------------------------

def test_list_shows_every_state_in_order_and_the_published_count(client, session, admin):
    add_faq(session, "Segunda", "PUBLICADA", orden=2)
    add_faq(session, "Primera", "BORRADOR", orden=1)
    add_faq(session, "Tercera", "INACTIVA", orden=3)

    html = client.get("/faq/").get_data(as_text=True)

    assert html.index("Primera") < html.index("Segunda") < html.index("Tercera")
    assert "1 de 6" in html
    assert "Borrador" in html and "Publicada" in html and "Inactiva" in html


def test_sidebar_links_to_the_section(client, session, admin):
    assert 'href="/faq/"' in client.get("/faq/").get_data(as_text=True)


# --- Crear y editar ---------------------------------------------------------------------

def test_create_saves_a_trimmed_draft(client, session, admin):
    response = client.post("/faq/create", data={"pregunta": "  ¿Dónde está el aula 5?  ", "respuesta": " En el edificio. ", "orden": "3"})

    assert response.status_code == 302
    faq = session.scalars(select(Faq)).one()
    assert (faq.pregunta, faq.respuesta, faq.orden, faq.estado, faq.origen) == (
        "¿Dónde está el aula 5?", "En el edificio.", 3, "BORRADOR", "MANUAL"
    )


def test_create_with_empty_order_uses_zero(client, session, admin):
    client.post("/faq/create", data={"pregunta": "P", "respuesta": "R", "orden": ""})
    assert session.scalars(select(Faq)).one().orden == 0


@pytest.mark.parametrize(
    "data, message",
    [
        ({"pregunta": "", "respuesta": "R"}, "Falta la pregunta."),
        ({"pregunta": "   ", "respuesta": "R"}, "Falta la pregunta."),
        ({"pregunta": "P", "respuesta": ""}, "Falta la respuesta."),
        ({"pregunta": "P" * 201, "respuesta": "R"}, "más de 200"),
        ({"pregunta": "P", "respuesta": "R" * 1001}, "más de 1000"),
        ({"pregunta": "P", "respuesta": "R", "orden": "-1"}, "El orden"),
        ({"pregunta": "P", "respuesta": "R", "orden": "1.5"}, "El orden"),
        ({"pregunta": "P", "respuesta": "R", "orden": "10000"}, "El orden"),
    ],
)
def test_create_rejects_invalid_input_and_says_why(client, session, admin, data, message):
    response = client.post("/faq/create", data=data)

    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert faq_count(session) == 0


def test_create_with_both_missing_lists_both(client, session, admin):
    html = client.post("/faq/create", data={}).get_data(as_text=True)
    assert "Falta la pregunta." in html and "Falta la respuesta." in html


def test_create_keeps_what_was_typed_after_an_error(client, session, admin):
    html = client.post("/faq/create", data={"pregunta": "Mi pregunta", "respuesta": ""}).get_data(as_text=True)
    assert 'value="Mi pregunta"' in html


def test_edit_changes_the_texts_and_keeps_the_state(client, session, admin):
    faq = add_faq(session, estado="PUBLICADA")

    form = client.get(f"/faq/{faq.id}/edit").get_data(as_text=True)
    assert "¿Cuándo es la inscripción?" in form and "Está publicada" in form

    response = client.post(f"/faq/{faq.id}/edit", data={"pregunta": "Nueva", "respuesta": "Otra", "orden": "4"})
    assert response.status_code == 302
    session.refresh(faq)
    assert (faq.pregunta, faq.respuesta, faq.orden, faq.estado) == ("Nueva", "Otra", 4, "PUBLICADA")


def test_edit_with_invalid_input_changes_nothing(client, session, admin):
    faq = add_faq(session)
    response = client.post(f"/faq/{faq.id}/edit", data={"pregunta": "", "respuesta": "Otra"})

    assert response.status_code == 400
    session.refresh(faq)
    assert faq.respuesta == "Del 2 al 10 de marzo."


@pytest.mark.parametrize("method, path", [("get", "/faq/99/edit"), ("post", "/faq/99/edit"), ("post", "/faq/99/publish"), ("post", "/faq/99/deactivate")])
def test_missing_faq_redirects_to_the_list_with_a_message(client, session, admin, method, path):
    response = getattr(client, method)(path, data={"pregunta": "P", "respuesta": "R"})
    assert response.status_code == 302
    assert "La pregunta frecuente no existe." in flashes(client)


# --- Publicar y desactivar --------------------------------------------------------------

def test_publish_and_deactivate_change_what_the_chat_lists(client, session, admin):
    faq = add_faq(session)

    client.post(f"/faq/{faq.id}/publish")
    assert [f["id"] for f in client.get("/api/v1/chat/faqs").get_json()["faqs"]] == [faq.id]

    client.post(f"/faq/{faq.id}/deactivate")
    session.refresh(faq)
    assert faq.estado == "INACTIVA"
    assert client.get("/api/v1/chat/faqs").get_json()["faqs"] == []

    # Una inactiva se puede volver a publicar.
    client.post(f"/faq/{faq.id}/publish")
    session.refresh(faq)
    assert faq.estado == "PUBLICADA"


def test_seventh_publication_is_rejected_with_a_message(client, session, admin):
    for i in range(6):
        add_faq(session, f"P{i}", "PUBLICADA")
    seventh = add_faq(session, "Séptima")

    response = client.post(f"/faq/{seventh.id}/publish")

    assert response.status_code == 302
    session.refresh(seventh)
    assert seventh.estado == "BORRADOR"
    assert any("Ya hay 6 preguntas publicadas" in m for m in flashes(client))


def test_republishing_a_published_one_does_not_count_against_the_limit(client, session, admin):
    faqs = [add_faq(session, f"P{i}", "PUBLICADA") for i in range(6)]
    client.post(f"/faq/{faqs[0].id}/publish")
    assert not any("Ya hay" in m for m in flashes(client))


def test_publish_and_deactivate_require_post(client, session, admin):
    faq = add_faq(session)
    assert client.get(f"/faq/{faq.id}/publish").status_code == 405
    assert client.get(f"/faq/{faq.id}/deactivate").status_code == 405


def test_deactivating_a_draft_keeps_it_out_of_the_chat(client, session, admin):
    faq = add_faq(session)
    client.post(f"/faq/{faq.id}/deactivate")
    session.refresh(faq)
    assert faq.estado == "INACTIVA"
    assert "Pregunta frecuente desactivada." in flashes(client)


def test_answer_line_breaks_are_stored_as_newlines(client, session, admin):
    # 1000 caracteres para el navegador, que cuenta cada salto como uno.
    answer = "\r\n".join(["x" * 99] * 10) + "x"
    response = client.post("/faq/create", data={"pregunta": "P", "respuesta": answer})

    assert response.status_code == 302
    stored = session.scalars(select(Faq)).one().respuesta
    assert "\r" not in stored and len(stored) == 1000


def test_texts_are_escaped_in_the_list(client, session, admin):
    add_faq(session, "<script>alert(1)</script>")
    html = client.get("/faq/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_deactivate_asks_in_a_page_modal_not_a_browser_dialog(client, session, admin):
    faq = add_faq(session, "<b>Pregunta</b>", "PUBLICADA")
    html = client.get("/faq/").get_data(as_text=True)

    assert "confirm(" not in html
    assert 'id="deactivate-modal"' in html
    assert f'data-action="/faq/{faq.id}/deactivate"' in html
    assert 'data-question="&lt;b&gt;Pregunta&lt;/b&gt;"' in html


def test_same_order_lists_the_older_first(client, session, admin):
    add_faq(session, "Antigua", "PUBLICADA", orden=1)
    add_faq(session, "Nueva", "PUBLICADA", orden=1)
    questions = [f["question"] for f in client.get("/api/v1/chat/faqs").get_json()["faqs"]]
    assert questions == ["Antigua", "Nueva"]
