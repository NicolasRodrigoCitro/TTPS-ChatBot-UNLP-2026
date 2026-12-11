import math

from flask import Blueprint, render_template, request
from sqlalchemy import func, select
from src.core.conversation.conversation import Conversacion
from src.core.database import db
from src.web.controllers.auth_controller import login_required

conversation_blueprint = Blueprint("conversation", __name__, url_prefix="/conversation")

POR_PAGINA = 20


@conversation_blueprint.get("/")
@login_required
def index():
    total = db.session.scalar(select(func.count()).select_from(Conversacion))
    total_paginas = max(1, math.ceil(total / POR_PAGINA))

    # Página pedida, acotada al rango válido
    pagina = request.args.get("page", 1, type=int)
    pagina = min(max(pagina, 1), total_paginas)

    conversaciones = db.session.scalars(
        select(Conversacion)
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
        active_page="conversaciones",
    )
