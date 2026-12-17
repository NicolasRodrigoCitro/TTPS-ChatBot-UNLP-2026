"""Backoffice: estado de cada mensaje en la vista de una conversación (D-008)."""

import re

from src.core.conversation.conversation import Conversacion
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta


def test_view_shows_each_message_state(app, client, session, monkeypatch):
    # La configuración de testing no define SECRET_KEY: sin ella no hay sesión de login.
    monkeypatch.setitem(app.config, "SECRET_KEY", "test")
    estados = {n: EstadoRespuesta(nombre=n) for n in ("OK", "TIMEOUT", "ERROR_API")}
    session.add_all(estados.values())
    conversacion = Conversacion(titulo="Prueba")
    session.add(conversacion)
    session.flush()
    session.add_all([
        Mensaje(conversacion_id=conversacion.id, autor="USUARIO", contenido="Hola"),
        Mensaje(conversacion_id=conversacion.id, autor="BOT", contenido="Caído",
                estado_respuesta=estados["ERROR_API"]),
        Mensaje(conversacion_id=conversacion.id, autor="BOT", contenido="Respuesta",
                estado_respuesta=estados["OK"]),
    ])
    session.commit()

    with client.session_transaction() as s:
        s["user_id"] = 1
    html = client.get(f"/conversation/{conversacion.id}/view").get_data(as_text=True)

    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    states = [re.sub(r"<[^>]+>|\s+", " ", r).split() for r in rows if "Hola" in r or "Caído" in r or "Respuesta" in r]
    assert any("USUARIO" in r and "—" in r for r in states)
    assert any("Caído" in r and "ERROR_API" in r for r in states)
    assert any("Respuesta" in r and "OK" in r for r in states)
