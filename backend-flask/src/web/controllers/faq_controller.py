"""Backoffice de preguntas frecuentes (US #19, context/specs/faq.md, D-027).

Dos estados: activa (ocupa una de las MAX_PUBLISHED posiciones del chat) o inactiva.
Activar es ocupar una posición; desactivar, dejarla libre. Eliminar es lógico: la fila
queda (las conversaciones la referencian) pero no se ve en ningún lado.
"""

from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import select

from src.core.database import db
from src.core.faq.faq import (
    MAX_ANSWER_LENGTH,
    MAX_PUBLISHED,
    MAX_QUESTION_LENGTH,
    ORIGIN_MANUAL,
    ORIGIN_SUGGESTED,
    STATE_INACTIVE,
    STATE_PUBLISHED,
    Faq,
)
from src.web.controllers.auth_controller import login_required

faq_blueprint = Blueprint("faq", __name__, url_prefix="/faq")

SLOT_FIELDS = [f"slot_{position}" for position in range(1, MAX_PUBLISHED + 1)]
# En el formulario, la pregunta que se crea o edita ocupa su casillero con este valor.
CURRENT = "current"


class PositionsError(Exception):
    pass


def _visible():
    return select(Faq).where(Faq.fecha_eliminacion.is_(None))


def _slots() -> list[Faq | None]:
    """Las activas en sus casilleros (índice 0 = posición 1).

    Si el `orden` guardado no es una posición válida y única (datos anteriores a D-027),
    se ubican en el orden en que las muestra el chat, para que el panel coincida con él.
    """
    active = db.session.scalars(
        _visible().where(Faq.estado == STATE_PUBLISHED).order_by(Faq.orden, Faq.id)
    ).all()[:MAX_PUBLISHED]
    slots: list[Faq | None] = [None] * MAX_PUBLISHED
    orders = [faq.orden for faq in active]
    if all(1 <= order <= MAX_PUBLISHED for order in orders) and len(set(orders)) == len(orders):
        for faq in active:
            slots[faq.orden - 1] = faq
    else:
        slots[: len(active)] = active
    return slots


def _apply_positions(chosen: list[int | None]) -> None:
    """Deja activas exactamente las de `chosen`, cada una en su posición, y el resto inactivas."""
    ids = [faq_id for faq_id in chosen if faq_id is not None]
    if len(ids) != len(set(ids)):
        raise PositionsError("Una pregunta no puede ocupar dos posiciones.")
    found = db.session.scalars(_visible().where(Faq.id.in_(ids))).all() if ids else []
    if len(found) != len(ids):
        raise PositionsError("Alguna de las preguntas ya no existe. Recarga la página y vuelve a intentarlo.")
    position_of = {faq_id: position for position, faq_id in enumerate(chosen, start=1) if faq_id is not None}
    for faq in db.session.scalars(_visible().where(Faq.estado == STATE_PUBLISHED)).all():
        if faq.id not in position_of:
            faq.estado, faq.orden = STATE_INACTIVE, 0
    for faq in found:
        faq.estado, faq.orden = STATE_PUBLISHED, position_of[faq.id]


def _read_slots(current_id: int | None = None) -> list[int | None] | None:
    """Los casilleros enviados, o None si el formulario no los trae."""
    if not any(field in request.form for field in SLOT_FIELDS):
        return None
    chosen: list[int | None] = []
    for field in SLOT_FIELDS:
        value = (request.form.get(field) or "").strip()
        if not value:
            chosen.append(None)
        elif value == CURRENT and current_id is not None:
            chosen.append(current_id)
        elif value.isascii() and value.isdigit():
            chosen.append(int(value))
        else:
            raise PositionsError("Las posiciones enviadas no son válidas.")
    return chosen


def _read_ids() -> list[int]:
    return [int(value) for value in request.form.getlist("ids") if value.isascii() and value.isdigit()]


def _read_form() -> tuple[dict, list[str]]:
    """Lee el formulario y devuelve los valores y qué falta o está mal."""
    values = {
        "pregunta": (request.form.get("pregunta") or "").strip(),
        # El navegador manda los saltos de línea del textarea como \r\n, pero maxlength los cuenta como uno.
        "respuesta": (request.form.get("respuesta") or "").replace("\r\n", "\n").strip(),
        # Solo al crear: una propuesta que se termina a mano conserva su origen (US #22).
        "origen": ORIGIN_SUGGESTED if request.form.get("origen") == ORIGIN_SUGGESTED else ORIGIN_MANUAL,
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
    return values, errors


def _board(current: Faq | None = None, editing: bool = False, submitted: bool = False) -> dict:
    """Datos del panel de posiciones (faq/_positions.html y static/scripts/faq_positions.js).

    Con `submitted`, tras un error del formulario, conserva lo que el administrador había
    movido en el panel (solo valores que siguen siendo preguntas del panel).
    """
    items = [{"id": str(faq.id), "question": faq.pregunta}
             for faq in db.session.scalars(_visible().order_by(Faq.id)).all()]
    current_value = None
    if editing:
        current_value = str(current.id) if current else CURRENT
        if current is None:
            items.append({"id": CURRENT, "question": ""})
    slots = [str(faq.id) if faq else None for faq in _slots()]
    if submitted and any(field in request.form for field in SLOT_FIELDS):
        known = {item["id"] for item in items}
        sent = [(request.form.get(field) or "").strip() for field in SLOT_FIELDS]
        chosen = [value if value in known else None for value in sent]
        filled = [value for value in chosen if value]
        if len(filled) == len(set(filled)):
            slots = chosen
    return {
        "slots": slots,
        "items": items,
        "current": current_value,
    }


def _render_form(values: dict, faq: Faq | None = None, status: int = 200):
    return (
        render_template(
            "faq/form.html",
            faq=faq,
            values=values,
            board=_board(faq, editing=True, submitted=status == 400),
            is_active=faq is not None and faq in _slots(),
            max_question=MAX_QUESTION_LENGTH,
            max_answer=MAX_ANSWER_LENGTH,
            active_page="preguntas",
        ),
        status,
    )


def _get_or_none(faq_id: int) -> Faq | None:
    faq = db.session.scalar(_visible().where(Faq.id == faq_id))
    if faq is None:
        flash("La pregunta frecuente no existe.", "danger")
    return faq


def _done(count: int, verb: str) -> str:
    return f"1 pregunta frecuente {verb}" if count == 1 else f"{count} preguntas frecuentes {verb}s"


def _save_with_positions(faq: Faq, values: dict, existing: bool):
    """Guarda el formulario y, si trae los casilleros, las posiciones. None si salió bien."""
    try:
        db.session.flush()
        chosen = _read_slots(faq.id)
        if chosen is not None:
            _apply_positions(chosen)
    except PositionsError as error:
        db.session.rollback()
        flash(str(error), "danger")
        return _render_form(values, faq if existing else None, status=400)
    db.session.commit()
    return None


@faq_blueprint.get("/")
@login_required
def index():
    position_of = {faq.id: position for position, faq in enumerate(_slots()) if faq}
    faqs = db.session.scalars(_visible()).all()
    # Primero las activas, como en el chat; después las inactivas, la última tocada arriba.
    faqs.sort(key=lambda faq: (0, position_of[faq.id], 0.0) if faq.id in position_of
              else (1, 0, -faq.fecha_actualizacion.timestamp()))
    return render_template(
        "faq/index.html",
        faqs=faqs,
        active_ids=set(position_of),
        board=_board(),
        max_published=MAX_PUBLISHED,
        active_page="preguntas",
    )


@faq_blueprint.get("/create")
@login_required
def create():
    return _render_form({"pregunta": "", "respuesta": "", "origen": ORIGIN_MANUAL})


@faq_blueprint.post("/create")
@login_required
def create_post():
    values, errors = _read_form()
    if errors:
        for error in errors:
            flash(error, "danger")
        return _render_form(values, status=400)
    faq = Faq(pregunta=values["pregunta"], respuesta=values["respuesta"], orden=0, estado=STATE_INACTIVE,
              origen=values["origen"])
    db.session.add(faq)
    failed = _save_with_positions(faq, values, existing=False)
    if failed:
        return failed
    if faq.estado == STATE_PUBLISHED:
        flash("Pregunta frecuente creada: ya aparece en el chat.", "success")
    else:
        flash("Pregunta frecuente creada como inactiva. Actívala para que aparezca en el chat.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.get("/<int:faq_id>/edit")
@login_required
def edit(faq_id: int):
    faq = _get_or_none(faq_id)
    if faq is None:
        return redirect(url_for("faq.index"))
    return _render_form({"pregunta": faq.pregunta, "respuesta": faq.respuesta, "origen": faq.origen}, faq)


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
    failed = _save_with_positions(faq, values, existing=True)
    if failed:
        return failed
    flash("Pregunta frecuente guardada.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.post("/positions")
@login_required
def positions():
    try:
        chosen = _read_slots()
        if chosen is None:
            abort(400)
        _apply_positions(chosen)
    except PositionsError as error:
        db.session.rollback()
        flash(str(error), "danger")
        return redirect(url_for("faq.index"))
    db.session.commit()
    flash("Posiciones guardadas: el chat ya las muestra así.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.post("/<int:faq_id>/activate")
@login_required
def activate(faq_id: int):
    faq = _get_or_none(faq_id)
    if faq is None:
        return redirect(url_for("faq.index"))
    slots = _slots()
    if faq not in slots:
        if None not in slots:
            flash(
                f"Las {MAX_PUBLISHED} posiciones del chat están ocupadas. Desactiva una, "
                "o arrastra esta pregunta sobre otra en el panel «En el chat» para reemplazarla.",
                "danger",
            )
            return redirect(url_for("faq.index"))
        slots[slots.index(None)] = faq
        _apply_positions([slot.id if slot else None for slot in slots])
        db.session.commit()
    flash("Pregunta frecuente activada: ya aparece en el chat.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.post("/deactivate")
@login_required
def deactivate():
    faqs = db.session.scalars(_visible().where(Faq.id.in_(_read_ids()))).all()
    if not faqs:
        flash("Elige al menos una pregunta frecuente.", "danger")
        return redirect(url_for("faq.index"))
    active = [faq for faq in _slots() if faq in faqs]
    for faq in faqs:
        faq.estado, faq.orden = STATE_INACTIVE, 0
    db.session.commit()
    if active:
        flash(f"{_done(len(active), 'desactivada')}: ya no {'aparece' if len(active) == 1 else 'aparecen'} en el chat.",
              "success")
    else:
        flash("Ya estaban inactivas: el chat no cambia.", "success")
    return redirect(url_for("faq.index"))


@faq_blueprint.post("/delete")
@login_required
def delete():
    faqs = db.session.scalars(_visible().where(Faq.id.in_(_read_ids()))).all()
    if not faqs:
        flash("Elige al menos una pregunta frecuente.", "danger")
        return redirect(url_for("faq.index"))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for faq in faqs:
        # Borrado lógico (D-027): sus consultas siguen apuntando a ella.
        faq.estado, faq.orden, faq.fecha_eliminacion = STATE_INACTIVE, 0, now
    db.session.commit()
    flash(f"{_done(len(faqs), 'eliminada')}.", "success")
    return redirect(url_for("faq.index"))
