import math
import uuid
from datetime import date, datetime, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import func, select
from src.core.conversation.conversation import Conversacion
from src.core.database import db
from src.web.controllers.auth_controller import login_required

conversation_blueprint = Blueprint("conversation", __name__, url_prefix="/conversation")

POR_PAGINA = 20


def _parse_fecha(valor):
    """Convierte 'YYYY-MM-DD' en date; devuelve None si viene vacío o es inválido."""
    try:
        return date.fromisoformat(valor) if valor else None
    except ValueError:
        return None


def _leer_filtros():
    """Lee los filtros de la query string y devuelve solo los que tienen valor."""
    filtros = {
        "q": request.args.get("q", "").strip(),
        "favorita": request.args.get("favorita", ""),
        "desde": request.args.get("desde", ""),
        "hasta": request.args.get("hasta", ""),
    }
    if filtros["favorita"] not in ("si", "no"):
        filtros["favorita"] = ""
    for campo in ("desde", "hasta"):
        if not _parse_fecha(filtros[campo]):
            filtros[campo] = ""
    return {k: v for k, v in filtros.items() if v}


def _aplicar_filtros(consulta, filtros):
    if "q" in filtros:
        # Escapamos los comodines de LIKE para que se busquen literalmente
        texto = (
            filtros["q"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        consulta = consulta.where(Conversacion.titulo.ilike(f"%{texto}%", escape="\\"))

    if "favorita" in filtros:
        consulta = consulta.where(Conversacion.es_favorita.is_(filtros["favorita"] == "si"))

    if "desde" in filtros:
        desde = datetime.combine(_parse_fecha(filtros["desde"]), datetime.min.time())
        consulta = consulta.where(Conversacion.fecha_ultima_interaccion >= desde)

    if "hasta" in filtros:
        # 'hasta' es inclusivo: todo lo anterior al día siguiente
        hasta = datetime.combine(_parse_fecha(filtros["hasta"]) + timedelta(days=1), datetime.min.time())
        consulta = consulta.where(Conversacion.fecha_ultima_interaccion < hasta)

    return consulta


@conversation_blueprint.get("/")
@login_required
def index():
    filtros = _leer_filtros()

    total = db.session.scalar(
        _aplicar_filtros(select(func.count()).select_from(Conversacion), filtros)
    )
    total_paginas = max(1, math.ceil(total / POR_PAGINA))

    # Página pedida, acotada al rango válido
    pagina = request.args.get("page", 1, type=int)
    pagina = min(max(pagina, 1), total_paginas)

    conversaciones = db.session.scalars(
        _aplicar_filtros(select(Conversacion), filtros)
        .order_by(Conversacion.fecha_ultima_interaccion.desc())
        .limit(POR_PAGINA)
        .offset((pagina - 1) * POR_PAGINA)
    ).all()

    return render_template(
        "conversation/index.html",
        conversaciones=conversaciones,
        pagina=pagina,
        total_paginas=total_paginas,
        total=total,
        filtros=filtros,
        active_page="conversaciones",
    )


@conversation_blueprint.post("/<uuid:conversacion_id>/favorita")
@login_required
def toggle_favorita(conversacion_id: uuid.UUID):
    conversacion = db.session.get(Conversacion, conversacion_id)

    if not conversacion:
        flash("Conversación no encontrada", "danger")
    else:
        conversacion.es_favorita = not conversacion.es_favorita
        db.session.commit()

    # Volver al listado conservando página y filtros (solo rutas internas)
    siguiente = request.form.get("next", "")
    if not siguiente.startswith("/") or siguiente.startswith("//"):
        siguiente = url_for("conversation.index")
    return redirect(siguiente)



@conversation_blueprint.get("/<uuid:conversacion_id>/view")
@login_required
def view(conversacion_id: uuid.UUID):
    conversacion = db.session.get(Conversacion, conversacion_id)

    mensajes = conversacion.mensajes

    pagina = request.args.get("page", 1, type=int)

    filtros = _leer_filtros()

    if not conversacion:
        flash("Conversación no encontrada", "danger")
        return redirect(url_for("conversation.index"))
    
    return render_template(
        "conversation/view.html",
        conversacion=conversacion,
        mensajes=mensajes,
        pagina=pagina,
        filtros=filtros,
    )

