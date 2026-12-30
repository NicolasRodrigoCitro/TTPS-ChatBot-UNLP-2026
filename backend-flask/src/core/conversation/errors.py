"""Errores de la API de chat. Cada uno tiene el `code` que recibe el frontend."""

import uuid
from typing import Optional


class ChatError(Exception):
    code = "internal_error"
    # Texto que recibe el cliente. El detalle técnico (`detail`) solo va al log.
    public_message = "error interno"
    expose_detail = False

    def __init__(self, detail: str = "", conversation_id: Optional[uuid.UUID] = None):
        super().__init__(detail)
        self.detail = detail
        # Se devuelve al frontend para que conserve el ID aunque la consulta falle.
        self.conversation_id = conversation_id


class InvalidRequest(ChatError):
    code = "invalid_request"
    expose_detail = True


class ConversationNotFound(ChatError):
    code = "conversation_not_found"
    public_message = "la conversación no existe"


class RequestCancelled(ChatError):
    code = "request_cancelled"
    public_message = "la consulta fue cancelada"


class AgentTimeout(ChatError):
    code = "agent_timeout"
    public_message = "el agente no respondió a tiempo"


class AgentUnavailable(ChatError):
    code = "agent_unavailable"
    public_message = "el agente no está disponible"


class FaqNotFound(ChatError):
    code = "faq_not_found"
    public_message = "la pregunta frecuente no existe"
