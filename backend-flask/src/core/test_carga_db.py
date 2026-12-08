from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import app  # Ajusta si usas una factory como: from src.web import create_app
from src.core.database import db
from src.core.conversation.conversation import Conversacion
from src.core.conversation.message import Mensaje
from src.core.conversation.response_state import EstadoRespuesta


def probar_carga():
    with app.app_context():
        # 1. Asegurar que existan los estados de respuesta
        nombres_estados = ["OK", "TIMEOUT", "SIN_INFO", "ERROR_API"]
        for nombre in nombres_estados:
            existe = db.session.scalar(
                select(EstadoRespuesta).where(EstadoRespuesta.nombre == nombre)
            )
            if not existe:
                db.session.add(EstadoRespuesta(nombre=nombre))
        db.session.commit()

        # Recuperar el estado 'OK' para el mensaje del bot
        estado_ok = db.session.scalar(
            select(EstadoRespuesta).where(EstadoRespuesta.nombre == "OK")
        )

        # 2. Crear una conversación
        conv = Conversacion(
            titulo="Consulta sobre inscripciones UNLP",
            es_favorita=True,
            activa=True,
        )
        db.session.add(conv)
        db.session.flush()  # Genera conv.id sin cerrar la transacción aún

        # 3. Crear los 2 mensajes (USUARIO sin estado, BOT con estado 'OK')
        msg_usuario = Mensaje(
            conversacion_id=conv.id,
            autor="USUARIO",
            contenido="¿Hasta cuándo puedo inscribirme a las materias?",
            estado_respuesta_id=None,
        )
        msg_bot = Mensaje(
            conversacion_id=conv.id,
            autor="BOT",
            contenido="Las inscripciones están abiertas hasta el viernes a las 18 hs.",
            estado_respuesta_id=estado_ok.id,
        )

        db.session.add_all([msg_usuario, msg_bot])
        db.session.commit()

        # 4. Verificar leyendo desde PostgreSQL
        conv_guardada = db.session.get(Conversacion, conv.id)
        print(f"\nConversación creada: {conv_guardada.id} | {conv_guardada.titulo}")
        for m in conv_guardada.mensajes:
            estado = m.estado_respuesta.nombre if m.estado_respuesta else "NULL"
            print(f"  - [{m.autor}] ({estado}): {m.contenido}")

        # 5. Prueba rápida de que el CHECK de PostgreSQL bloquea datos inválidos
        print("\nProbando constraint (BOT sin estado)...")
        try:
            msg_invalido = Mensaje(
                conversacion_id=conv.id,
                autor="BOT",
                contenido="Este mensaje debería fallar",
                estado_respuesta_id=None,
            )
            db.session.add(msg_invalido)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            print("OK: PostgreSQL rechazó correctamente el mensaje del BOT sin estado.")


if __name__ == "__main__":
    probar_carga()