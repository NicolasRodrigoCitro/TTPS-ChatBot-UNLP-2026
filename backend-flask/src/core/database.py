from flask_sqlalchemy_lite import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase
from werkzeug.security import generate_password_hash

from src.core.migrations import migrate

db = SQLAlchemy()

class Base(DeclarativeBase):
    pass

# Configurar la base de datos en la app flask
def init_app(app):
    db.init_app(app)

    return app

def reset_db():
    
    print("Resetting database...")
    engine = db.get_engine()

    #Importar todos los modelos al iniciar la app para registrarlos en Base.metadata
    from src.core.auth.user import User  # noqa: F401
    from src.core.conversation.response_state import EstadoRespuesta  # noqa: F401
    from src.core.conversation.conversation import Conversacion  # noqa: F401
    from src.core.conversation.message import Mensaje  # noqa: F401
    from src.core.faq.faq import Faq, FaqConsulta  # noqa: F401


    try:
        # SQLAlchemy URL may hide password; show full repr for debugging
        url = engine.url
        try:
            url_str = url.render_as_string(hide_password=False)
        except Exception:
            url_str = str(url)
        print(f"Engine URL (repr): {repr(url_str)}")
    except Exception as e:
        print(f"Could not obtain engine URL: {e}")

    # El esquema sale de las migraciones, así la base queda con su versión registrada.
    with engine.begin() as connection:
        Base.metadata.drop_all(connection)
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
        migrate(connection)

    from src.core.auth.user import User as Usuario, UserRole
    from src.core.conversation.response_state import EstadoRespuesta    
    superAdmin = Usuario(
        nombre="Super",
        apellido="Admin",
        email="admin@gmail.com",
        password_hash=generate_password_hash("admin123"),
        role=UserRole.ADMIN,
        active=True,
        system_admin=True,
    )

    estados = [
        EstadoRespuesta(nombre="OK"),
        EstadoRespuesta(nombre="TIMEOUT"),
        EstadoRespuesta(nombre="SIN_INFO"),
        EstadoRespuesta(nombre="ERROR_API"),
    ]
    db.session.add_all(estados)
    db.session.add(superAdmin)
    db.session.commit()

    print("Database reset. Superadmin created!")
