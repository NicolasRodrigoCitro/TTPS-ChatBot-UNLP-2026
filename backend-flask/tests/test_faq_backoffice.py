"""Backoffice de preguntas frecuentes (US #19, context/specs/faq.md, D-027)."""

import json
import re

import pytest
from sqlalchemy import func, select

from src.core.auth.user import User
from src.core.faq.faq import Faq

CHAT_FAQS = "/api/v1/chat/faqs"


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


def add_faq(session, pregunta="¿Cuándo es la inscripción?", estado="INACTIVA", orden=0):
    faq = Faq(pregunta=pregunta, respuesta="Del 2 al 10 de marzo.", estado=estado, orden=orden)
    session.add(faq)
    session.commit()
    return faq


def active(session, pregunta, position):
    return add_faq(session, pregunta, "PUBLICADA", position)


def flashes(client):
    with client.session_transaction() as s:
        return [message for _, message in s.get("_flashes", [])]


def faq_count(session):
    return session.scalar(select(func.count()).select_from(Faq))


def chat_questions(client):
    return [f["question"] for f in client.get(CHAT_FAQS).get_json()["faqs"]]


def slots(*values):
    """Formulario de casilleros: slot_1 … slot_6."""
    padded = list(values) + [""] * (6 - len(values))
    return {f"slot_{i}": "" if v is None else str(v) for i, v in enumerate(padded, start=1)}


def board_data(html):
    match = re.search(r'<script type="application/json" data-faq-board-data>(.*?)</script>', html, re.S)
    return json.loads(match.group(1))


# --- Login ----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "method, path",
    [
        ("get", "/faq/"),
        ("get", "/faq/create"),
        ("post", "/faq/create"),
        ("get", "/faq/{id}/edit"),
        ("post", "/faq/{id}/edit"),
        ("post", "/faq/{id}/activate"),
        ("post", "/faq/deactivate"),
        ("post", "/faq/delete"),
        ("post", "/faq/positions"),
    ],
)
def test_every_route_requires_login(client, session, method, path):
    faq = add_faq(session)
    data = {"pregunta": "x", "respuesta": "y", "ids": [str(faq.id)], **slots(faq.id)}
    response = getattr(client, method)(path.format(id=faq.id), data=data)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    session.refresh(faq)
    assert (faq.pregunta, faq.estado, faq.fecha_eliminacion) == ("¿Cuándo es la inscripción?", "INACTIVA", None)
    assert faq_count(session) == 1


# --- Listado ----------------------------------------------------------------------------

def test_list_shows_active_first_in_chat_order_then_inactive(client, session, admin):
    add_faq(session, "Inactiva vieja")
    active(session, "Segunda", 2)
    active(session, "Primera", 1)
    add_faq(session, "Borrador de la etapa 2", "BORRADOR")

    html = client.get("/faq/").get_data(as_text=True)
    table = html[html.index("<table"):]

    assert table.index("Primera") < table.index("Segunda") < table.index("Borrador de la etapa 2")
    assert "2 de 6" in html
    assert table.count(">Activa<") == 2 and table.count(">Inactiva<") == 2
    assert "Borrador<" not in table and "Publicada" not in table


def test_rows_offer_activate_or_deactivate_and_a_separate_delete(client, session, admin):
    on = active(session, "Activa", 1)
    off = add_faq(session, "Inactiva")
    html = client.get("/faq/").get_data(as_text=True)

    assert f'action="/faq/{off.id}/activate"' in html and f'action="/faq/{on.id}/activate"' not in html
    deactivate_rows = re.findall(r'data-bs-target="#deactivate-modal"\s+data-id="(\d+)"', html)
    assert deactivate_rows == [str(on.id)]
    assert html.count('data-bs-target="#delete-modal"') == 3  # dos filas y la barra de selección
    assert "btn-delete" in html


def test_sidebar_links_to_the_section(client, session, admin):
    assert 'href="/faq/"' in client.get("/faq/").get_data(as_text=True)


def test_texts_are_escaped_in_the_list_and_the_board(client, session, admin):
    add_faq(session, "<script>alert(1)</script>")
    html = client.get("/faq/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert board_data(html)["items"][0]["question"] == "<script>alert(1)</script>"


def test_confirmations_are_page_modals_not_browser_dialogs(client, session, admin):
    add_faq(session, "P", "PUBLICADA", 1)
    html = client.get("/faq/").get_data(as_text=True)

    assert "confirm(" not in html and "alert(" not in html and "<dialog" not in html
    assert 'id="deactivate-modal"' in html and 'id="delete-modal"' in html
    assert "No se puede deshacer" in html and "Eliminar definitivamente" in html
    assert "conservan sus mensajes" not in html


def test_board_shows_the_active_in_their_positions(client, session, admin):
    a = active(session, "A", 3)
    b = active(session, "B", 1)
    c = add_faq(session, "C")

    board = board_data(client.get("/faq/").get_data(as_text=True))

    assert board["slots"] == [str(b.id), None, str(a.id), None, None, None]
    assert {i["id"] for i in board["items"]} == {str(a.id), str(b.id), str(c.id)}
    assert board["current"] is None


def test_board_follows_the_chat_order_when_old_orders_are_not_positions(client, session, admin):
    # Datos de la etapa 2: órdenes repetidos o fuera de 1..6.
    x = active(session, "X", 40)
    y = active(session, "Y", 0)
    z = active(session, "Z", 0)

    board = board_data(client.get("/faq/").get_data(as_text=True))

    assert board["slots"][:3] == [str(y.id), str(z.id), str(x.id)]
    assert chat_questions(client) == ["Y", "Z", "X"]


# --- Posiciones ------------------------------------------------------------------------

def test_saving_positions_activates_orders_and_deactivates_the_rest(client, session, admin):
    a = active(session, "A", 1)
    b = active(session, "B", 2)
    c = add_faq(session, "C")

    response = client.post("/faq/positions", data=slots(None, c.id, a.id))

    assert response.status_code == 302
    assert chat_questions(client) == ["C", "A"]
    for faq in (a, b, c):
        session.refresh(faq)
    assert (a.estado, a.orden, b.estado, b.orden, c.estado, c.orden) == ("PUBLICADA", 3, "INACTIVA", 0, "PUBLICADA", 2)
    assert "Posiciones guardadas: el chat ya las muestra así." in flashes(client)


@pytest.mark.parametrize("bad", ["x", "-1", "current"])
def test_positions_reject_invalid_values(client, session, admin, bad):
    a = active(session, "A", 1)
    client.post("/faq/positions", data=slots(bad))
    session.refresh(a)
    assert (a.estado, a.orden) == ("PUBLICADA", 1)
    assert "Las posiciones enviadas no son válidas." in flashes(client)


def test_positions_reject_a_question_in_two_slots(client, session, admin):
    a = add_faq(session, "A")
    client.post("/faq/positions", data=slots(a.id, a.id))
    session.refresh(a)
    assert a.estado == "INACTIVA"
    assert "Una pregunta no puede ocupar dos posiciones." in flashes(client)


@pytest.mark.parametrize("deleted", [True, False])
def test_positions_reject_missing_or_deleted_questions(client, session, admin, deleted):
    a = active(session, "A", 1)
    other = add_faq(session, "B")
    if deleted:
        client.post("/faq/delete", data={"ids": [str(other.id)]})
    target = other.id if deleted else 999
    client.post("/faq/positions", data=slots(target))
    session.refresh(a)
    assert (a.estado, a.orden) == ("PUBLICADA", 1)
    assert any("ya no existe" in m for m in flashes(client))


def test_positions_without_slots_is_a_bad_request(client, session, admin):
    assert client.post("/faq/positions", data={}).status_code == 400


# --- Activar y desactivar ----------------------------------------------------------------

def test_activate_takes_the_first_free_position(client, session, admin):
    active(session, "A", 1)
    active(session, "C", 3)
    b = add_faq(session, "B")

    client.post(f"/faq/{b.id}/activate")

    session.refresh(b)
    assert (b.estado, b.orden) == ("PUBLICADA", 2)
    assert chat_questions(client) == ["A", "B", "C"]
    assert "Pregunta frecuente activada: ya aparece en el chat." in flashes(client)


def test_activate_normalizes_old_orders(client, session, admin):
    active(session, "Y", 0)
    active(session, "X", 40)
    n = add_faq(session, "N")

    client.post(f"/faq/{n.id}/activate")

    assert chat_questions(client) == ["Y", "X", "N"]
    assert sorted(f.orden for f in session.scalars(select(Faq).where(Faq.estado == "PUBLICADA"))) == [1, 2, 3]


def test_activate_with_every_position_taken_is_rejected(client, session, admin):
    for i in range(6):
        active(session, f"P{i}", i + 1)
    seventh = add_faq(session, "Séptima")

    response = client.post(f"/faq/{seventh.id}/activate")

    assert response.status_code == 302
    session.refresh(seventh)
    assert seventh.estado == "INACTIVA"
    assert any("Las 6 posiciones del chat están ocupadas" in m for m in flashes(client))


def test_activating_an_active_one_changes_nothing(client, session, admin):
    faqs = [active(session, f"P{i}", i + 1) for i in range(6)]
    client.post(f"/faq/{faqs[0].id}/activate")
    session.refresh(faqs[0])
    assert faqs[0].orden == 1
    assert not any("ocupadas" in m for m in flashes(client))


def test_deactivate_one_or_several(client, session, admin):
    a = active(session, "A", 1)
    b = active(session, "B", 2)
    c = active(session, "C", 3)

    client.post("/faq/deactivate", data={"ids": [str(a.id)]})
    assert "1 pregunta frecuente desactivada: ya no aparece en el chat." in flashes(client)
    client.post("/faq/deactivate", data={"ids": [str(b.id), str(c.id)]})
    assert "2 preguntas frecuentes desactivadas: ya no aparecen en el chat." in flashes(client)

    assert chat_questions(client) == []
    for faq in (a, b, c):
        session.refresh(faq)
        assert (faq.estado, faq.orden, faq.fecha_eliminacion) == ("INACTIVA", 0, None)


@pytest.mark.parametrize("path", ["/faq/deactivate", "/faq/delete"])
def test_bulk_actions_without_valid_ids_say_so(client, session, admin, path):
    add_faq(session)
    client.post(path, data={"ids": ["abc", "999"]})
    assert "Elige al menos una pregunta frecuente." in flashes(client)
    assert session.scalar(select(func.count()).select_from(Faq).where(Faq.fecha_eliminacion.is_not(None))) == 0


@pytest.mark.parametrize("path", ["/faq/{id}/activate", "/faq/deactivate", "/faq/delete", "/faq/positions"])
def test_actions_require_post(client, session, admin, path):
    faq = add_faq(session)
    assert client.get(path.format(id=faq.id)).status_code == 405


# --- Eliminar (lógico) --------------------------------------------------------------------

def test_delete_hides_them_everywhere_but_keeps_the_rows(client, session, admin):
    a = active(session, "A", 1)
    b = add_faq(session, "B")
    keep = add_faq(session, "Queda")

    client.post("/faq/delete", data={"ids": [str(a.id), str(b.id)]})

    assert "2 preguntas frecuentes eliminadas." in flashes(client)
    assert faq_count(session) == 3
    session.refresh(a)
    assert (a.estado, a.orden) == ("INACTIVA", 0) and a.fecha_eliminacion is not None
    assert chat_questions(client) == []
    html = client.get("/faq/").get_data(as_text=True)
    assert ">A<" not in html and ">B<" not in html and "Queda" in html
    assert [i["id"] for i in board_data(html)["items"]] == [str(keep.id)]


@pytest.mark.parametrize("method, path", [("get", "/faq/{id}/edit"), ("post", "/faq/{id}/edit"), ("post", "/faq/{id}/activate")])
def test_a_deleted_one_is_like_a_missing_one(client, session, admin, method, path):
    faq = add_faq(session)
    client.post("/faq/delete", data={"ids": [str(faq.id)]})
    flashes(client)
    response = getattr(client, method)(path.format(id=faq.id), data={"pregunta": "P", "respuesta": "R"})
    assert response.status_code == 302
    assert "La pregunta frecuente no existe." in flashes(client)
    session.refresh(faq)
    assert faq.estado == "INACTIVA"


def test_a_deleted_one_cannot_be_chosen_in_the_chat(client, session, admin):
    faq = active(session, "A", 1)
    client.post("/faq/delete", data={"ids": [str(faq.id)]})
    response = client.post(f"/api/v1/chat/faqs/{faq.id}/ask", json={})
    assert response.status_code == 404


# --- Crear y editar ---------------------------------------------------------------------

def test_create_saves_a_trimmed_inactive_one(client, session, admin):
    response = client.post("/faq/create", data={"pregunta": "  ¿Dónde está el aula 5?  ", "respuesta": " En el edificio. "})

    assert response.status_code == 302
    faq = session.scalars(select(Faq)).one()
    assert (faq.pregunta, faq.respuesta, faq.orden, faq.estado, faq.origen) == (
        "¿Dónde está el aula 5?", "En el edificio.", 0, "INACTIVA", "MANUAL"
    )
    assert "Pregunta frecuente creada como inactiva. Actívala para que aparezca en el chat." in flashes(client)


def test_create_placed_in_a_position_replaces_the_one_there(client, session, admin):
    old = active(session, "Vieja", 1)
    other = add_faq(session, "Otra")

    client.post("/faq/create", data={"pregunta": "Nueva", "respuesta": "R", **slots("current", other.id)})

    assert chat_questions(client) == ["Nueva", "Otra"]
    session.refresh(old)
    assert old.estado == "INACTIVA"
    assert "Pregunta frecuente creada: ya aparece en el chat." in flashes(client)


def test_create_with_invalid_positions_saves_nothing(client, session, admin):
    a = active(session, "A", 1)
    response = client.post("/faq/create", data={"pregunta": "Nueva", "respuesta": "R", **slots("current", "current")})

    assert response.status_code == 400
    assert "Una pregunta no puede ocupar dos posiciones." in response.get_data(as_text=True)
    assert 'value="Nueva"' in response.get_data(as_text=True)
    assert faq_count(session) == 1
    session.refresh(a)
    assert a.estado == "PUBLICADA"


def test_create_form_has_only_cancel_and_save_and_the_board(client, session, admin):
    a = active(session, "A", 1)
    html = client.get("/faq/create").get_data(as_text=True)

    assert re.findall(r'<button type="submit"[^>]*>\s*<i[^>]*></i>\s*([^<]+?)\s*<', html) == ["Guardar"]
    assert "Cancelar" in html and "Vista en el chat" in html and "Inactivas" in html
    board = board_data(html)
    assert board["current"] == "current"
    assert board["slots"][0] == str(a.id)
    assert {"id": "current", "question": ""} in board["items"]


@pytest.mark.parametrize(
    "data, message",
    [
        ({"pregunta": "", "respuesta": "R"}, "Falta la pregunta."),
        ({"pregunta": "   ", "respuesta": "R"}, "Falta la pregunta."),
        ({"pregunta": "P", "respuesta": ""}, "Falta la respuesta."),
        ({"pregunta": "P" * 201, "respuesta": "R"}, "más de 200"),
        ({"pregunta": "P", "respuesta": "R" * 1001}, "más de 1000"),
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


def test_edit_changes_the_texts_and_keeps_the_position(client, session, admin):
    faq = active(session, "¿Cuándo es la inscripción?", 2)

    form = client.get(f"/faq/{faq.id}/edit").get_data(as_text=True)
    assert "¿Cuándo es la inscripción?" in form and "Está activa" in form
    board = board_data(form)
    assert board["current"] == str(faq.id) and board["slots"][1] == str(faq.id)

    response = client.post(f"/faq/{faq.id}/edit", data={"pregunta": "Nueva", "respuesta": "Otra", **slots(None, faq.id)})
    assert response.status_code == 302
    session.refresh(faq)
    assert (faq.pregunta, faq.respuesta, faq.orden, faq.estado) == ("Nueva", "Otra", 2, "PUBLICADA")


def test_edit_can_move_this_and_other_questions(client, session, admin):
    faq = add_faq(session, "Esta")
    other = active(session, "Otra", 1)

    client.post(f"/faq/{faq.id}/edit", data={"pregunta": "Esta", "respuesta": "R", **slots("current", None, other.id)})

    assert chat_questions(client) == ["Esta", "Otra"]
    session.refresh(other)
    assert other.orden == 3


def test_edit_without_slots_leaves_positions_alone(client, session, admin):
    faq = active(session, "A", 4)
    client.post(f"/faq/{faq.id}/edit", data={"pregunta": "A2", "respuesta": "R"})
    session.refresh(faq)
    assert (faq.estado, faq.orden) == ("PUBLICADA", 4)


def test_edit_with_invalid_input_changes_nothing(client, session, admin):
    faq = add_faq(session)
    response = client.post(f"/faq/{faq.id}/edit", data={"pregunta": "", "respuesta": "Otra"})

    assert response.status_code == 400
    session.refresh(faq)
    assert faq.respuesta == "Del 2 al 10 de marzo."


@pytest.mark.parametrize("method, path", [("get", "/faq/99/edit"), ("post", "/faq/99/edit"), ("post", "/faq/99/activate")])
def test_missing_faq_redirects_to_the_list_with_a_message(client, session, admin, method, path):
    response = getattr(client, method)(path, data={"pregunta": "P", "respuesta": "R"})
    assert response.status_code == 302
    assert "La pregunta frecuente no existe." in flashes(client)


def test_answer_line_breaks_are_stored_as_newlines(client, session, admin):
    # 1000 caracteres para el navegador, que cuenta cada salto como uno.
    answer = "\r\n".join(["x" * 99] * 10) + "x"
    response = client.post("/faq/create", data={"pregunta": "P", "respuesta": answer})

    assert response.status_code == 302
    stored = session.scalars(select(Faq)).one().respuesta
    assert "\r" not in stored and len(stored) == 1000


def test_deactivate_counts_only_the_ones_that_were_active(client, session, admin):
    a = active(session, "A", 1)
    b = add_faq(session, "B")
    client.post("/faq/deactivate", data={"ids": [str(a.id), str(b.id)]})
    assert "1 pregunta frecuente desactivada: ya no aparece en el chat." in flashes(client)
    client.post("/faq/deactivate", data={"ids": [str(b.id)]})
    assert "Ya estaban inactivas: el chat no cambia." in flashes(client)


def test_a_form_error_keeps_what_was_moved_in_the_board(client, session, admin):
    a = active(session, "A", 1)
    b = add_faq(session, "B")
    response = client.post("/faq/create", data={"pregunta": "Nueva", "respuesta": "", **slots(b.id, "current")})

    assert response.status_code == 400
    assert board_data(response.get_data(as_text=True))["slots"] == [str(b.id), "current", None, None, None, None]
    session.refresh(a)
    assert (a.estado, a.orden) == ("PUBLICADA", 1)


def test_the_form_says_active_only_if_it_holds_a_position(client, session, admin):
    for i in range(7):  # datos de la etapa 2: la séptima no entra en el chat
        last = active(session, f"P{i}", 0)
    assert "Está activa" not in client.get(f"/faq/{last.id}/edit").get_data(as_text=True)
    first = session.scalars(select(Faq).order_by(Faq.id)).first()
    assert "Está activa" in client.get(f"/faq/{first.id}/edit").get_data(as_text=True)
