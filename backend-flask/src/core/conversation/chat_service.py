"""Lógica de la API de chat: guardar la conversación y consultar al agente.

Contrato en context/specs/backend-api-chat.md (US #16, D-005, D-008).
"""

import logging
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import exists, select
from sqlalchemy.orm import selectinload

from src.core import agent_client
from src.core.conversation import generar_titulo_conversacion
from src.core.conversation.conversation import Conversacion
from src.core.conversation.errors import (
    AgentTimeout,
    AgentUnavailable,
    ChatError,
    ConversationNotFound,
    RequestCancelled,
)
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta
from src.core.database import db

logger = logging.getLogger(__name__)

AUTHOR_USER = "USUARIO"
AUTHOR_BOT = "BOT"

# Textos que ve el usuario (US #3); se guardan como contenido del mensaje BOT de error.
TEXT_TIMEOUT = "No pudimos procesar tu consulta en este momento."
TEXT_UNAVAILABLE = (
    "Servicio de la Facultad fuera de servicio. No pudimos procesar tu consulta "
    "en este momento: haz otra consulta o inténtalo más tarde."
)

STATUS_BY_STATE = {
    "OK": "ok",
    "TIMEOUT": "timeout",
    "ERROR_API": "agent_error",
    "SIN_INFO": "no_info",
}


class RequestRegistry:
    """Consultas en curso y cancelaciones, en memoria.

    Alcanza porque Flask corre en un único proceso (`python app.py`). Con varios
    procesos habría que llevarlo a la base u otro almacenamiento compartido.

    La cancelación de una consulta en curso vale hasta que termina, por más que n8n
    tarde. El vencimiento es para las que llegan antes que su envío.
    """

    def __init__(self, cancelled_ttl_seconds: float = 300, max_cancelled: int = 10_000):
        self._lock = threading.Lock()
        self._in_flight: dict[uuid.UUID, uuid.UUID] = {}
        self._cancelled_in_flight: set[uuid.UUID] = set()
        self._cancelled: dict[uuid.UUID, float] = {}
        self._ttl = cancelled_ttl_seconds
        # El endpoint de cancelar es público: el tope evita que el registro crezca sin límite.
        self._max_cancelled = max_cancelled

    def start(self, request_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        with self._lock:
            self._in_flight[request_id] = conversation_id

    def finish(self, request_id: uuid.UUID) -> None:
        with self._lock:
            self._in_flight.pop(request_id, None)
            self._cancelled_in_flight.discard(request_id)

    def cancel(self, request_id: uuid.UUID) -> Optional[uuid.UUID]:
        """Marca la consulta como cancelada (aunque todavía no haya llegado) y
        devuelve su conversación si está en curso."""
        now = time.monotonic()
        with self._lock:
            if len(self._cancelled) >= self._max_cancelled:
                self._cancelled = {
                    rid: until for rid, until in self._cancelled.items() if until > now
                }
                while len(self._cancelled) >= self._max_cancelled:
                    # Se descarta la más antigua (los dict conservan el orden de inserción).
                    del self._cancelled[next(iter(self._cancelled))]
            self._cancelled[request_id] = now + self._ttl
            if request_id in self._in_flight:
                self._cancelled_in_flight.add(request_id)
            return self._in_flight.get(request_id)

    def is_cancelled(self, request_id: uuid.UUID) -> bool:
        with self._lock:
            if request_id in self._cancelled_in_flight:
                return True
            until = self._cancelled.get(request_id)
            return until is not None and until > time.monotonic()


registry = RequestRegistry()


@dataclass
class SendResult:
    conversation: Conversacion
    user_message: Mensaje
    reply: Mensaje


def _utcnow() -> datetime:
    # Las columnas son DateTime sin zona: se guardan en UTC (D-008).
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _active_conversation(conversation_id: uuid.UUID) -> Conversacion:
    """La API pública trata una conversación dada de baja como inexistente (D-009)."""
    conversation = db.session.get(Conversacion, conversation_id)
    if conversation is None or not conversation.activa:
        raise ConversationNotFound(f"no existe la conversación {conversation_id}")
    return conversation


def _state(nombre: str) -> EstadoRespuesta:
    state = db.session.scalar(select(EstadoRespuesta).where(EstadoRespuesta.nombre == nombre))
    if state is None:
        raise RuntimeError(f"Falta el estado de respuesta '{nombre}' (¿se ejecutó reset-db?)")
    return state


def _pending_user_message(conversation: Conversacion, text: str) -> Optional[Mensaje]:
    """En un reintento, el último mensaje del usuario si es el mismo texto y sigue
    sin una respuesta OK (D-008)."""
    last_user = db.session.scalar(
        select(Mensaje)
        .where(Mensaje.conversacion_id == conversation.id, Mensaje.autor == AUTHOR_USER)
        .order_by(Mensaje.fecha_hora.desc(), Mensaje.id.desc())
        .limit(1)
    )
    if last_user is None or last_user.contenido != text:
        return None
    answered = db.session.scalar(
        select(
            exists()
            .where(
                Mensaje.conversacion_id == conversation.id,
                Mensaje.autor == AUTHOR_BOT,
                Mensaje.id > last_user.id,
            )
            .where(Mensaje.estado_respuesta_id == EstadoRespuesta.id)
            .where(EstadoRespuesta.nombre == "OK")
        )
    )
    return None if answered else last_user


def _add_message(conversation: Conversacion, autor: str, contenido: str,
                 estado: Optional[str] = None) -> Mensaje:
    now = _utcnow()
    message = Mensaje(
        conversacion=conversation,
        autor=autor,
        contenido=contenido,
        estado_respuesta=_state(estado) if estado else None,
        fecha_hora=now,
    )
    db.session.add(message)
    conversation.fecha_ultima_interaccion = now
    return message


def send_message(text: str, conversation_id: Optional[uuid.UUID],
                 request_id: uuid.UUID, retry: bool = False) -> SendResult:
    """Guarda la consulta, pide la respuesta al agente y la guarda.

    El mensaje del usuario se confirma antes de llamar a n8n, así queda registrado
    aunque haya error, tiempo agotado o cancelación (D-005).
    """
    if conversation_id is not None:
        conversation = _active_conversation(conversation_id)
        conv_id = conversation_id
    else:
        # El UUID se genera aquí para conocerlo sin releer la fila después del commit.
        conv_id = uuid.uuid4()
        now = _utcnow()
        conversation = Conversacion(
            id=conv_id,
            titulo=generar_titulo_conversacion(text),
            fecha_creacion=now,
            fecha_ultima_interaccion=now,
        )
        db.session.add(conversation)

    # Se registra antes del commit: un cancel que llegue apenas se guarda la
    # conversación ya puede devolver su ID.
    registry.start(request_id, conv_id)
    try:
        user_message = None
        if retry and conversation_id is not None:
            user_message = _pending_user_message(conversation, text)
        if user_message is None:
            user_message = _add_message(conversation, AUTHOR_USER, text)
        db.session.commit()
        # Desde aquí y hasta que responda el agente no se toca la base: así no queda
        # una transacción abierta (ni una conexión ocupada) durante la espera.
        return _ask_and_save(conversation, conv_id, user_message, text, request_id)
    finally:
        registry.finish(request_id)


def _ask_and_save(conversation: Conversacion, conv_id: uuid.UUID, user_message: Mensaje,
                  text: str, request_id: uuid.UUID) -> SendResult:
    try:
        if registry.is_cancelled(request_id):
            raise RequestCancelled("cancelada antes de consultar al agente", conv_id)
        try:
            output = agent_client.ask_agent(text, str(conv_id))
        except (AgentTimeout, AgentUnavailable) as e:
            e.conversation_id = conv_id
            if registry.is_cancelled(request_id):
                raise RequestCancelled("cancelada mientras esperaba al agente", conv_id) from e
            logger.warning("Falla del agente en la conversación %s: %s", conv_id, e.detail)
            if isinstance(e, AgentTimeout):
                _add_message(conversation, AUTHOR_BOT, TEXT_TIMEOUT, "TIMEOUT")
            else:
                _add_message(conversation, AUTHOR_BOT, TEXT_UNAVAILABLE, "ERROR_API")
            db.session.commit()
            raise

        if registry.is_cancelled(request_id):
            raise RequestCancelled("cancelada mientras esperaba al agente", conv_id)
        reply = _add_message(conversation, AUTHOR_BOT, output, "OK")
        db.session.commit()
        return SendResult(conversation, user_message, reply)
    except ChatError:
        raise
    except Exception as e:
        # El mensaje del usuario ya está guardado: el frontend necesita el ID igual.
        db.session.rollback()
        logger.exception("Error inesperado en la conversación %s", conv_id)
        raise ChatError(f"error inesperado: {e}", conv_id) from e


def get_messages(conversation_id: uuid.UUID) -> list[Mensaje]:
    """Mensajes de la conversación en orden cronológico; el id desempata."""
    _active_conversation(conversation_id)
    return list(db.session.scalars(
        select(Mensaje)
        .where(Mensaje.conversacion_id == conversation_id)
        .options(selectinload(Mensaje.estado_respuesta))
        .order_by(Mensaje.fecha_hora, Mensaje.id)
    ))


def close_conversation(conversation_id: uuid.UUID) -> None:
    """Baja lógica al iniciar una nueva conversación (D-009). Es idempotente; el
    backoffice la sigue viendo como inactiva."""
    conversation = db.session.get(Conversacion, conversation_id)
    if conversation is None:
        raise ConversationNotFound(f"no existe la conversación {conversation_id}")
    if conversation.activa:
        conversation.activa = False
        db.session.commit()


def cancel_request(request_id: uuid.UUID) -> Optional[uuid.UUID]:
    return registry.cancel(request_id)


def serialize_message(message: Mensaje) -> dict:
    is_user = message.autor == AUTHOR_USER
    return {
        "id": message.id,
        "author": "user" if is_user else "assistant",
        "content": message.contenido,
        "created_at": message.fecha_hora.replace(tzinfo=timezone.utc).isoformat(),
        "status": None if is_user else STATUS_BY_STATE.get(message.estado_respuesta.nombre),
    }
