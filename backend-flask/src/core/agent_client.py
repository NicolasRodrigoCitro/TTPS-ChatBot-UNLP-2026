"""Cliente del agente IA (webhook de n8n)."""

from typing import Optional

import httpx
from flask import current_app

from src.core.conversation.errors import AgentTimeout, AgentUnavailable

CONNECT_TIMEOUT_SECONDS = 5.0


def ask_agent(message: str, session_id: str, faq: Optional[dict] = None,
              faq_draft: bool = False) -> str:
    """Envía la consulta a n8n y devuelve el texto de la respuesta.

    n8n usa `sessionId` como clave de la memoria de la conversación (D-005).
    `faq` ({question, answer}) es la pregunta frecuente sobre la que pregunta el
    estudiante: va aparte de `message` para que la salvaguarda del workflow siga
    analizando solo lo que escribió el estudiante (D-026).
    `faq_draft` pide una respuesta para publicar como pregunta frecuente: completa, sin
    preguntas ni ofrecimientos (US #22).
    Lanza AgentTimeout si n8n no responde a tiempo y AgentUnavailable ante
    cualquier otra falla (sin conexión, HTTP distinto de 200 o respuesta inválida).
    """
    url = current_app.config.get("N8N_WEBHOOK_ASK")
    if not url:
        raise AgentUnavailable("N8N_WEBHOOK_ASK no está configurada")

    payload = {"message": message, "sessionId": session_id}
    if faq is not None:
        payload["faq"] = faq
    if faq_draft:
        payload["faq_draft"] = True
    timeout = httpx.Timeout(
        current_app.config["N8N_TIMEOUT_SECONDS"], connect=CONNECT_TIMEOUT_SECONDS
    )
    try:
        response = httpx.post(
            url, json=payload, timeout=timeout
        )
    except httpx.ConnectTimeout as e:
        # No llegó a conectarse: es una caída, no una demora del agente.
        raise AgentUnavailable(f"sin conexión con n8n: {e}") from e
    except httpx.TimeoutException as e:
        raise AgentTimeout(f"n8n no respondió a tiempo: {e}") from e
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise AgentUnavailable(f"error de comunicación con n8n: {e}") from e

    if response.status_code != 200:
        raise AgentUnavailable(f"n8n respondió HTTP {response.status_code}")

    try:
        data = response.json()
    except ValueError as e:
        raise AgentUnavailable("n8n respondió algo que no es JSON") from e

    output = data.get("output") if isinstance(data, dict) else None
    if not isinstance(output, str) or not output.strip():
        raise AgentUnavailable("la respuesta de n8n no tiene 'output'")
    return output
