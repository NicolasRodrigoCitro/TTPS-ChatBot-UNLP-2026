from flask import Flask, redirect, url_for
from sqlalchemy import text
from src.core.config import config_by_name
from src.core.database import Base, db, reset_db
from src.web.controllers.auth_controller import authentication_blueprint
from src.web.controllers.user_controller import user_blueprint
from src.web.controllers.document_controller import document_blueprint
from src.web.controllers.system_controller import system_blueprint
from src.web.controllers.status_controller import status_blueprint
from src.web.controllers.conversation_controller import conversation_blueprint
from src.web.controllers.chat_api_controller import chat_api_blueprint
from src.web.controllers.faq_controller import faq_blueprint
from src.web.controllers.faq_suggestion_controller import faq_suggestion_blueprint

#Importar todos los modelos al iniciar la app para registrarlos en Base.metadata
from src.core.auth.user import User  
from src.core.conversation.response_state import EstadoRespuesta  
from src.core.conversation.conversation import Conversacion  
from src.core.conversation.message import Mensaje  
from src.core.faq.faq import Faq, FaqConsulta

from src.core.board.document import Document
import os
def create_app(env='development', static_folder=None):
    # template_folder es relativo al directorio donde está __init__.py (src/)
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))      # .../project/src
    PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))  # .../project
    
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "web", "templates"),
        static_folder=os.path.join(PROJECT_ROOT, "static")
    )
    # Cargar configuración según el entorno
    app.config.from_object(config_by_name[env])
    
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

    db.init_app(app)

    # Registro de blueprints
    app.register_blueprint(authentication_blueprint)
    app.register_blueprint(user_blueprint)
    app.register_blueprint(document_blueprint)
    app.register_blueprint(system_blueprint)
    app.register_blueprint(status_blueprint)
    app.register_blueprint(conversation_blueprint)
    app.register_blueprint(chat_api_blueprint)
    app.register_blueprint(faq_blueprint)
    app.register_blueprint(faq_suggestion_blueprint)
    
    @app.route('/')
    def root():
        return redirect(url_for('authentication.login'))

    # Comandos
    @app.cli.command('reset-db')
    def reset_db_command():
        reset_db()

    @app.cli.command('create-faq-tables')
    def create_faq_tables_command():
        """Crea las tablas de preguntas frecuentes si faltan, y sus columnas nuevas.

        No borra nada ni toca otras tablas: create_all saltea las que ya existen, y la
        columna que agregó D-027 se añade solo si falta. Hasta adoptar Alembic, los cambios
        de esquema son solo tablas nuevas (D-016, D-017).
        """
        engine = db.get_engine()
        Base.metadata.create_all(engine, tables=[Faq.__table__, FaqConsulta.__table__])
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE faqs ADD COLUMN IF NOT EXISTS fecha_eliminacion TIMESTAMP WITHOUT TIME ZONE"))
        print("Tablas de preguntas frecuentes listas: faqs, faq_consultas.")

    @app.cli.command('qdrant-orphans')
    def qdrant_orphans_command():
        """Lista los document_id de Qdrant sin documento en la base, o con otro título.

        reset-db borra la tabla de documentos pero no Qdrant: esos chunks siguen apareciendo
        en las búsquedas del agente, y un documento nuevo puede recibir el mismo id (por eso
        también se compara el título). Solo lee; para borrarlos, ver backend-flask/README.md.
        """
        from src.utils.qdrant_service import QdrantService

        summary = QdrantService().summarize_documents()
        titles = {doc.id: doc.title for doc in db.session.query(Document).all()}
        found = False
        for doc_id, entry in sorted(summary.items(), key=lambda item: str(item[0])):
            indexed = ", ".join(sorted(str(t) for t in entry['titles']))
            if doc_id not in titles:
                print(f"document_id={doc_id}: {entry['chunks']} chunks sin documento en la base (título indexado: {indexed})")
                found = True
            elif titles[doc_id] not in entry['titles']:
                print(f"document_id={doc_id}: {entry['chunks']} chunks con otro título (indexado: {indexed}; "
                      f"en la base: {titles[doc_id]}). Probablemente son de un documento anterior a reset-db.")
                found = True
        if not found:
            print("No hay chunks huérfanos en Qdrant.")

    return app

    