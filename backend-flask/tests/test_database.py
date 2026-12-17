"""Comprueba que la base de pruebas reproduce el esquema real de PostgreSQL."""

import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.core.conversation.conversation import Conversacion
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta


def test_conversation_gets_server_generated_uuid(session):
    conversation = Conversacion(titulo="Inscripción a cursadas")
    session.add(conversation)
    session.commit()

    assert isinstance(conversation.id, uuid.UUID)
    assert conversation.activa is True
    assert conversation.es_favorita is False


def test_bot_message_requires_response_state(session):
    conversation = Conversacion(titulo="Prueba")
    session.add(conversation)
    session.flush()
    session.add(Mensaje(conversacion_id=conversation.id, autor="BOT", contenido="Hola"))

    with pytest.raises(IntegrityError):
        session.flush()


def test_message_with_valid_state_is_saved(session):
    ok_state = EstadoRespuesta(nombre="OK")
    conversation = Conversacion(titulo="Prueba")
    session.add_all([ok_state, conversation])
    session.flush()
    session.add_all([
        Mensaje(conversacion_id=conversation.id, autor="USUARIO", contenido="¿Horarios?"),
        Mensaje(conversacion_id=conversation.id, autor="BOT", contenido="Lunes a viernes.",
                estado_respuesta_id=ok_state.id),
    ])
    session.commit()

    assert len(conversation.mensajes) == 2


def test_each_test_starts_with_empty_tables(session):
    # Los tests anteriores hicieron commit; la transacción de cada test se revierte.
    assert session.scalar(select(func.count()).select_from(Conversacion)) == 0
