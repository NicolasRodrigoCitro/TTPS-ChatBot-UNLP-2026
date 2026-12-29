"""Backoffice de preguntas frecuentes (US #19, context/specs/faq.md).

No se borran: se desactivan. Se crean en borrador y el chat muestra como mucho
MAX_PUBLISHED publicadas, así que no se puede publicar una más.
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import func, select

from src.core.database import db
from src.core.faq.faq import (
    MAX_ANSWER_LENGTH,
    MAX_PUBLISHED,
    MAX_QUESTION_LENGTH,
    STATE_DRAFT,
    STATE_INACTIVE,
    STATE_PUBLISHED,
    Faq,
)
from src.web.controllers.auth_controller import login_required

faq_blueprint = Blueprint("faq", __name__, url_prefix="/faq")

MAX_ORDER = 9999


def _published_count() -> int:
    return db.session.scalar(select(func.count()).select_from(Faq).where(Faq.estado == STATE_PUBLISHED))


def _read_form() -> tuple[dict, list[str]]:
    """Lee el formulario y devuelve los valores y qué falta o está mal."""
    values = {
        "pregunta": (request.form.get("pregunta") or "").strip(),
        # El navegador manda los saltos de línea del textarea como \r\n, pero maxlength los cuenta como uno.
        "respuesta": (request.form.get("respuesta") or "").replace("\r\n", "\n").strip(),
        "orden": (request.form.get("orden") or "").strip(),
    }
    errors = []
    if not values["pregunta"]:
        errors.append("Falta la pregunta.")
    elif len(values["pregunta"]) > MAX_QUESTION_LENGTH:
        errors.append(f"La pregunta tiene más de {MAX_QUESTION_LENGTH} caracteres.")
    if not values["respuesta"]:
        errors.append("Falta la respuesta.")
    elif len(values["respuesta"]) > MAX_ANSWER_LENGTH:
        errors.append(f"La respuesta tiene más de {MAX_ANSWER_LENGTH} caracteres.")
    if values["orden"] and not (values["orden"].isascii() and values["orden"].isdigit() and int(values["orden"]) <= MAX_ORDER):
        errors.append(f"El orden tiene que ser un número entero entre 0 y {MAX_ORDER}.")
    return values, errors


def _render_form(values: dict, faq: Faq | None = None, status: int = 200):
    return (
        render_template(
            "faq/form.html",
            faq=faq,
            values=values,
            max_question=MAX_QUESTION_LENGTH,
            max_answer=MAX_ANSWER_LENGTH,
            max_order=MAX_ORDER,
            active_page="preguntas",
        ),
        status,
    )


def _get_or_none(faq_id: int) -> Faq | None:
    faq = db.session.get(Faq, faq_id)
    if faq is None:
        flash("La pregunta frecuente no existe.", "danger")
    return faq


@faq_blueprint.get("/")
@login_required
def index():
    faqs = db.session.scalars(select(Faq).order_by(Faq.orden, Faq.id)).all()
    return render_template(
        "faq/index.html",
        faqs=faqs,
        published=sum(1 for faq in faqs if faq.estado == STATE_PUBLISHED),
        max_published=MAX_PUBLISHED,
        active_page="preguntas",
    )


@faq_blueprint.get("/create")
@login_required
def create():
    return _render_form({"pregunta": "", "respuesta": "", "orden": ""})


@faq_blueprint.post("/create")
@login_required
def create_post():
    values, errors = _read_form()
    if errors:
        for error in errors:
            flash(error, "danger")
        return _render_form(values, status=400)
    faq = Faq(
        pregunta=values["pregunta"],
        respuesta=values["respuesta"],
        orden=int(values["orden"] or 0),
        estado=STATE_DRAFT,
    )
    db.session.add(faq)
    db.session.commit()
    flash("Pregunta frecuente creada como borrador. Publícala para que aparezca en el chat.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.get("/<int:faq_id>/edit")
@login_required
def edit(faq_id: int):
    faq = _get_or_none(faq_id)
    if faq is None:
        return redirect(url_for("faq.index"))
    return _render_form({"pregunta": faq.pregunta, "respuesta": faq.respuesta, "orden": str(faq.orden)}, faq)


@faq_blueprint.post("/<int:faq_id>/edit")
@login_required
def edit_post(faq_id: int):
    faq = _get_or_none(faq_id)
    if faq is None:
        return redirect(url_for("faq.index"))
    values, errors = _read_form()
    if errors:
        for error in errors:
            flash(error, "danger")
        return _render_form(values, faq, status=400)
    faq.pregunta = values["pregunta"]
    faq.respuesta = values["respuesta"]
    faq.orden = int(values["orden"] or 0)
    db.session.commit()
    flash("Pregunta frecuente guardada.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.post("/<int:faq_id>/publish")
@login_required
def publish(faq_id: int):
    faq = _get_or_none(faq_id)
    if faq is None:
        return redirect(url_for("faq.index"))
    if faq.estado != STATE_PUBLISHED:
        if _published_count() >= MAX_PUBLISHED:
            flash(
                f"Ya hay {MAX_PUBLISHED} preguntas publicadas, el máximo que muestra el chat. "
                "Desactiva una antes de publicar otra.",
                "danger",
            )
            return redirect(url_for("faq.index"))
        faq.estado = STATE_PUBLISHED
        db.session.commit()
    flash("Pregunta frecuente publicada: ya aparece en el chat.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.post("/<int:faq_id>/deactivate")
@login_required
def deactivate(faq_id: int):
    faq = _get_or_none(faq_id)
    if faq is None:
        return redirect(url_for("faq.index"))
    was_published = faq.estado == STATE_PUBLISHED
    faq.estado = STATE_INACTIVE
    db.session.commit()
    flash("Pregunta frecuente desactivada" + (": ya no aparece en el chat." if was_published else "."), "success")
    return redirect(url_for("faq.index"))
