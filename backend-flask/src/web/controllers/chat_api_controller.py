"""API pública de chat para el frontend (context/specs/backend-api-chat.md)."""

import logging
import uuid

from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import HTTPException

from src.core.conversation import chat_service
from src.core.conversation.errors import ChatError, InvalidRequest
from src.core.database import db

logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1/chat"
MAX_MESSAGE_LENGTH = 1000
# Tope de la columna `faqs.id` (integer de PostgreSQL).
MAX_FAQ_ID = 2**31 - 1
# Tope del cuerpo de las peticiones de esta API (el backoffice no cambia: sube PDF).
MAX_BODY_BYTES = 16 * 1024

chat_api_blueprint = Blueprint("chat_api", __name__, url_prefix=API_PREFIX)

HTTP_STATUS_BY_CODE = {
    "invalid_request": 400,
    "invalid_message": 400,
    "conversation_not_found": 404,
    "faq_not_found": 404,
    "request_cancelled": 409,
    "agent_unavailable": 502,
    "agent_timeout": 504,
    "internal_error": 500,
}


class InvalidMessage(ChatError):
    code = "invalid_message"
    expose_detail = True


def _error_response(code: str, message: str, status: int, conversation_id=None):
    body = {"error": {"code": code, "message": message}}
    if conversation_id is not None:
        body["conversation_id"] = str(conversation_id)
    return jsonify(body), status


def _parse_optional_uuid(value, field: str):
    return None if value is None else _parse_uuid(value, field)


def _parse_faq_id(value, field: str = "faq_id") -> int:
    # bool es subclase de int: se rechaza aparte.
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= MAX_FAQ_ID:
        raise InvalidRequest(f"'{field}' debe ser un entero positivo")
    return value


def _parse_uuid(value, field: str) -> uuid.UUID:
    if not isinstance(value, str):
        raise InvalidRequest(f"'{field}' debe ser un UUID")
    try:
        return uuid.UUID(value)
    except ValueError as e:
        raise InvalidRequest(f"'{field}' no es un UUID válido") from e


# --- CORS: solo para esta API y solo para los orígenes configurados -------------

@chat_api_blueprint.before_request
def _preflight_and_size_limit():
    if request.method == "OPTIONS":
        return "", 204
    # content_length cubre el caso habitual; max_content_length, los cuerpos sin ese dato.
    request.max_content_length = MAX_BODY_BYTES
    if (request.content_length or 0) > MAX_BODY_BYTES:
        return _error_response("invalid_request", "el cuerpo es demasiado grande", 413)


@chat_api_blueprint.after_request
def _cors_headers(response):
    return _apply_cors(response)


def _apply_cors(response):
    response.vary.add("Origin")
    origin = request.headers.get("Origin")
    if origin and origin in current_app.config["CORS_ALLOWED_ORIGINS"]:
        response.headers["Access-Control-Allow-Origin"] = origin
        if request.method == "OPTIONS":
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            response.headers["Access-Control-Max-Age"] = "600"
    return response


# --- Errores en JSON -------------------------------------------------------------

@chat_api_blueprint.errorhandler(ChatError)
def _handle_chat_error(error: ChatError):
    message = error.detail if error.expose_detail else error.public_message
    return _error_response(
        error.code, message, HTTP_STATUS_BY_CODE[error.code], error.conversation_id
    )


@chat_api_blueprint.errorhandler(Exception)
def _handle_unexpected(error: Exception):
    if isinstance(error, HTTPException):
        # Flask elige este manejador antes que el de HTTPException a nivel app.
        return _handle_http_error(error)
    db.session.rollback()
    logger.exception("Error inesperado en la API de chat")
    return _error_response("internal_error", "error interno", 500)


@chat_api_blueprint.app_errorhandler(HTTPException)
def _handle_http_error(error: HTTPException):
    # Rutas inexistentes, métodos no permitidos, etc. Fuera de la API no cambia nada.
    if not request.path.startswith(API_PREFIX):
        return error
    status = error.code or 500
    code = "internal_error" if status >= 500 else "invalid_request"
    body, status = _error_response(code, error.name, status)
    # Si falló el enrutamiento no corre el after_request del blueprint.
    return _apply_cors(body), status


# --- Rutas -----------------------------------------------------------------------

@chat_api_blueprint.post("/messages")
def send_message():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise InvalidRequest("el cuerpo debe ser un objeto JSON")

    text = data.get("message")
    if not isinstance(text, str):
        raise InvalidRequest("'message' es obligatorio y debe ser texto")
    text = text.strip()
    if not text or len(text) > MAX_MESSAGE_LENGTH:
        raise InvalidMessage(f"'message' debe tener entre 1 y {MAX_MESSAGE_LENGTH} caracteres")

    conversation_id = _parse_optional_uuid(data.get("conversation_id"), "conversation_id")
    request_id = _parse_uuid(data.get("request_id"), "request_id")
    retry = data.get("retry", False)
    if not isinstance(retry, bool):
        raise InvalidRequest("'retry' debe ser booleano")
    # "Preguntar sobre esto": la pregunta frecuente elegida antes en la conversación (D-026).
    raw_faq_id = data.get("faq_id")
    faq_id = None if raw_faq_id is None else _parse_faq_id(raw_faq_id)

    result = chat_service.send_message(text, conversation_id, request_id, retry, faq_id)
    return jsonify({
        "conversation_id": str(result.conversation.id),
        "user_message": chat_service.serialize_message(result.user_message),
        "reply": chat_service.serialize_message(result.reply),
    })


@chat_api_blueprint.get("/conversations/<conversation_id>")
def get_conversation(conversation_id: str):
    parsed_id = _parse_uuid(conversation_id, "conversation_id")
    messages = chat_service.get_messages(parsed_id)
    faq_ids = chat_service.faq_ids_by_message(messages)
    return jsonify({
        "conversation_id": str(parsed_id),
        "messages": [chat_service.serialize_message(m, faq_ids.get(m.id)) for m in messages],
    })


@chat_api_blueprint.post("/conversations/<conversation_id>/close")
def close_conversation(conversation_id: str):
    parsed_id = _parse_uuid(conversation_id, "conversation_id")
    chat_service.close_conversation(parsed_id)
    return jsonify({"conversation_id": str(parsed_id)})


@chat_api_blueprint.post("/requests/<request_id>/cancel")
def cancel_request(request_id: str):
    conversation_id = chat_service.cancel_request(_parse_uuid(request_id, "request_id"))
    return jsonify({
        "conversation_id": str(conversation_id) if conversation_id else None,
    })


# --- Preguntas frecuentes (context/specs/faq.md) --------------------------------

@chat_api_blueprint.get("/faqs")
def list_faqs():
    return jsonify({"faqs": [
        {"id": faq.id, "question": faq.pregunta, "answer": faq.respuesta}
        for faq in chat_service.published_faqs()
    ]})


@chat_api_blueprint.post("/faqs/<faq_id>/ask")
def ask_faq(faq_id: str):
    # En la ruta llega como texto; en el cuerpo de /messages tiene que ser un número.
    parsed_faq_id = _parse_faq_id(int(faq_id) if faq_id.isascii() and faq_id.isdigit() else None, "id")
    # El cuerpo es opcional, pero si viene tiene que ser un objeto JSON válido.
    data = request.get_json(silent=True) if request.get_data() else {}
    if not isinstance(data, dict):
        raise InvalidRequest("el cuerpo debe ser un objeto JSON")
    conversation_id = _parse_optional_uuid(data.get("conversation_id"), "conversation_id")

    result = chat_service.ask_faq(parsed_faq_id, conversation_id)
    return jsonify({
        "conversation_id": str(result.conversation.id),
        "user_message": chat_service.serialize_message(result.user_message, parsed_faq_id),
        "reply": chat_service.serialize_message(result.reply, parsed_faq_id),
    })
