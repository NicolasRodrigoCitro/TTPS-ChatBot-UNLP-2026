"""Sugerencias de preguntas frecuentes en el backoffice (US #22, specs/faq.md).

La función se activa en la página de pausa y se ve en el estado del sistema. Los grupos
se calculan en cada pedido; desde un grupo, el agente propone una respuesta y queda una
pregunta frecuente inactiva, de origen sugerido, para revisar.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import requests
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from src.core import agent_client
from src.core.config_service import set_config
from src.core.conversation.errors import AgentTimeout, AgentUnavailable
from src.core.database import db
from src.core.faq.faq import MAX_ANSWER_LENGTH, MAX_QUESTION_LENGTH, ORIGIN_SUGGESTED, STATE_INACTIVE, Faq
from src.core.faq import suggestions
from src.web.controllers.auth_controller import login_required
from src.web.controllers.faq_controller import _render_form

faq_suggestion_blueprint = Blueprint("faq_suggestions", __name__, url_prefix="/faq/suggestions")

# Las fechas del formulario son de Argentina (-03:00, sin horario de verano); la base guarda UTC.
LOCAL_OFFSET = timedelta(hours=-3)
DEFAULT_DAYS = 30


def _today() -> date:
    return (datetime.now(timezone.utc) + LOCAL_OFFSET).date()


def _utc_start(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time()) - LOCAL_OFFSET


def _read_range() -> tuple[date | None, date | None, str | None]:
    try:
        start = date.fromisoformat(request.args.get("desde", ""))
        end = date.fromisoformat(request.args.get("hasta", ""))
    except ValueError:
        return None, None, "Elige las dos fechas del rango."
    if start.year < 2000 or end.year > 2999:
        return None, None, "Elige fechas entre los años 2000 y 2999."
    if start > end:
        return start, end, "La fecha de inicio es posterior a la de fin."
    return start, end, None


@faq_suggestion_blueprint.get("/")
@login_required
def index():
    enabled = suggestions.suggestions_enabled()
    min_conversations = current_app.config["FAQ_SUGGESTION_MIN_CONVERSATIONS"]
    today = _today()
    start, end = today - timedelta(days=DEFAULT_DAYS), today
    result = None
    if enabled and "desde" in request.args:
        start, end, error = _read_range()
        if error:
            flash(error, "danger")
            start, end = start or today - timedelta(days=DEFAULT_DAYS), end or today
        else:
            try:
                result = suggestions.suggest(
                    _utc_start(start), _utc_start(end + timedelta(days=1)),
                    current_app.config["FAQ_SUGGESTION_SIMILARITY"], min_conversations,
                )
            except (requests.RequestException, KeyError, ValueError) as error:
                current_app.logger.warning("Sugerencias: falló el cálculo de embeddings: %s", error)
                flash("No se pudieron agrupar las consultas: el servicio de embeddings (Ollama) no responde. "
                      "Inténtalo más tarde.", "danger")
    return render_template(
        "faq/suggestions.html",
        enabled=enabled,
        start=start,
        end=end,
        result=result,
        min_conversations=min_conversations,
        max_question=MAX_QUESTION_LENGTH,
        active_page="preguntas",
    )


@faq_suggestion_blueprint.post("/propose")
@login_required
def propose():
    if not suggestions.suggestions_enabled():
        flash("Las sugerencias de preguntas frecuentes están desactivadas.", "danger")
        return redirect(url_for("faq_suggestions.index"))
    question = (request.form.get("pregunta") or "").strip()
    if not question or len(question) > MAX_QUESTION_LENGTH:
        flash(f"La pregunta es obligatoria y tiene hasta {MAX_QUESTION_LENGTH} caracteres.", "danger")
        return redirect(url_for("faq_suggestions.index"))

    try:
        # Sesión nueva: la memoria de n8n no mezcla esta consulta con ninguna conversación.
        answer = agent_client.ask_agent(question, str(uuid.uuid4()), faq_draft=True).strip()
    except (AgentTimeout, AgentUnavailable) as error:
        current_app.logger.warning("Sugerencias: el agente no respondió: %s", error)
        flash("El agente no respondió o no pudo verificar los datos, así que no hay respuesta propuesta. "
              "Puedes escribirla a mano.", "warning")
        return _manual_form(question, "")

    answer = answer.replace("\r\n", "\n")
    if len(answer) > MAX_ANSWER_LENGTH:
        flash(f"La respuesta propuesta tiene {len(answer)} caracteres y el máximo es {MAX_ANSWER_LENGTH}: "
              "acórtala antes de guardar.", "warning")
        return _manual_form(question, answer)

    faq = Faq(pregunta=question, respuesta=answer, orden=0, estado=STATE_INACTIVE, origen=ORIGIN_SUGGESTED)
    db.session.add(faq)
    db.session.commit()
    flash("Propuesta creada como inactiva. Revisa la respuesta, corrígela si hace falta y actívala; "
          "si no sirve, elimínala.", "success")
    return redirect(url_for("faq.edit", faq_id=faq.id))


def _manual_form(question: str, answer: str):
    return _render_form({"pregunta": question, "respuesta": answer, "origen": ORIGIN_SUGGESTED})


@faq_suggestion_blueprint.post("/settings")
@login_required
def settings():
    enabled = bool(request.form.get("enabled"))
    try:
        set_config(suggestions.ENABLED_KEY, "true" if enabled else "false")
    except Exception as error:  # como la pausa: set_config ya deshizo la transacción
        current_app.logger.warning("Sugerencias: no se pudo guardar el interruptor: %s", error)
        flash("No se pudo guardar la configuración. Inténtalo de nuevo.", "danger")
        return redirect(url_for("system.pause"))
    flash("Sugerencias de preguntas frecuentes " + ("activadas." if enabled else "desactivadas."), "success")
    return redirect(url_for("system.pause"))
