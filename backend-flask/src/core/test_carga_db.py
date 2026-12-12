import sys
from datetime import datetime, timedelta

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


        # 3. Crear los mensajes (USUARIO sin estado, BOT con estado 'OK')
        ahora = datetime.now()

        msg_usuario1 = Mensaje(
            conversacion_id=conv.id,
            autor="USUARIO",
            fecha_hora = ahora + timedelta(minutes=0),
            contenido="¿Hasta cuándo puedo inscribirme a las materias?",
            estado_respuesta_id=None,
        )
        msg_bot1 = Mensaje(
            conversacion_id=conv.id,
            autor="BOT",
            fecha_hora = ahora + timedelta(minutes=1),
            contenido="Las inscripciones están abiertas hasta el viernes a las 18 hs.",
            estado_respuesta_id=estado_ok.id,
        )
        msg_usuario2 = Mensaje(
            conversacion_id=conv.id,
            autor="USUARIO",
            fecha_hora = ahora + timedelta(minutes=2),
            contenido="¿Hasta cuándo puedo inscribirme a Matematica 3?",
            estado_respuesta_id=None,
        )
        msg_bot2 = Mensaje(
            conversacion_id=conv.id,
            autor="BOT",
            fecha_hora = ahora + timedelta(minutes=3),
            contenido="Las inscripciones están abiertas hasta el lunes a las 18 hs.",
            estado_respuesta_id=estado_ok.id,
        )

        # Poniendo los mensajes fuera de orden para probar que ordena los mensajes por
        # el campo fecha_hora correctamente
        db.session.add_all([msg_usuario2, msg_bot2, msg_usuario1, msg_bot1])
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

LOREM_LARGO = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, "
    "quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat."
)

def test_mensaje_largo():
    """Carga una conversación con un mensaje largo (lorem ipsum)."""

    ## Pendiente : Testear como el sistema convierte un mensaje largo en título (según requerimientos)

    with app.app_context():
        # Asegurar que exista el estado 'OK' (requerido para el mensaje del BOT)
        estado_ok = db.session.scalar(
            select(EstadoRespuesta).where(EstadoRespuesta.nombre == "OK")
        )
        if not estado_ok:
            estado_ok = EstadoRespuesta(nombre="OK")
            db.session.add(estado_ok)
            db.session.flush()

        conv = Conversacion(
            titulo="Consulta extensa (lorem ipsum)",
            es_favorita=False,
            activa=True,
        )
        db.session.add(conv)
        db.session.flush()

        db.session.add_all([
            Mensaje(
                conversacion_id=conv.id,
                autor="USUARIO",
                contenido=LOREM_LARGO,
                estado_respuesta_id=None,
            ),
            Mensaje(
                conversacion_id=conv.id,
                autor="BOT",
                contenido="No encontré información sobre esa consulta.",
                estado_respuesta_id=estado_ok.id,
            ),
        ])
        db.session.commit()

        print(f"\nConversación creada: {conv.id} | {conv.titulo}")
        for m in conv.mensajes:
            print(f"  - [{m.autor}] ({len(m.contenido)} caracteres): {m.contenido}")


def test_paginado(cantidad=50):
    """Carga `cantidad` conversaciones (sin mensajes) para probar el listado/paginado."""
    with app.app_context():
        ahora = datetime.now()
        conversaciones = [
            Conversacion(
                titulo=f"Conversación de prueba #{i:02d}",
                # Fechas escalonadas para que el orden por última interacción sea visible
                fecha_creacion=ahora - timedelta(days=i),
                fecha_ultima_interaccion=ahora - timedelta(hours=i*5),
                es_favorita=(i % 7 == 0),
                activa=(i % 5 != 0),
            )
            for i in range(1, cantidad + 1)
        ]
        db.session.add_all(conversaciones)
        db.session.commit()
        print(f"Se crearon {len(conversaciones)} conversaciones de prueba.")


# Uso:
#   python -m src.core.test_carga_db            -> probar_carga()
#   python -m src.core.test_carga_db largo      -> test_mensaje_largo()
#   python -m src.core.test_carga_db paginado   -> test_paginado()
COMANDOS = {
    "carga": probar_carga,
    "largo": test_mensaje_largo,
    "paginado": test_paginado,
}

if __name__ == "__main__":
    comando = sys.argv[1] if len(sys.argv) > 1 else "carga"
    if comando not in COMANDOS:
        print(f"Comando desconocido: {comando}. Opciones: {', '.join(COMANDOS)}")
        sys.exit(1)
    COMANDOS[comando]()