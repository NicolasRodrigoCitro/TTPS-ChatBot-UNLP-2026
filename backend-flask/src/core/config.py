import os
from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()


def _split_origins(value):
    return [origen.strip() for origen in value.split(',') if origen.strip()]


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY')

    # API de chat (context/specs/backend-api-chat.md)
    N8N_WEBHOOK_ASK = os.getenv('N8N_WEBHOOK_ASK')
    N8N_TIMEOUT_SECONDS = float(os.getenv('N8N_TIMEOUT_SECONDS', '350'))
    CORS_ALLOWED_ORIGINS = _split_origins(os.getenv('CORS_ALLOWED_ORIGINS', 'http://localhost:4200'))

    # Sugerencias de preguntas frecuentes (US #22, specs/faq.md). El umbral depende del
    # modelo de embeddings: se calibra con scripts/calibrar_sugerencias_faq.py.
    FAQ_SUGGESTION_SIMILARITY = min(max(float(os.getenv('FAQ_SUGGESTION_SIMILARITY', '0.80')), 0.0), 1.0)
    # Al menos 2: una consulta aislada no es frecuente.
    FAQ_SUGGESTION_MIN_CONVERSATIONS = max(2, int(os.getenv('FAQ_SUGGESTION_MIN_CONVERSATIONS', '3')))


class DevelopmentConfig(Config):
    DEBUG = True
    
    # Build database URL from individual components
    DB_NAME = os.getenv('DB_NAME', 'chatbot_db')
    DB_USER = os.getenv('DB_USER', 'postgres')
    DB_PASSWORD = os.getenv('DB_PASSWORD', 'postgres')
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = os.getenv('DB_PORT', '5432')
    
    # flask-sqlalchemy-lite requires SQLALCHEMY_ENGINES dict
    # Usamos URL.create() para manejar caracteres especiales en credenciales
    # client_encoding='utf8' resuelve UnicodeDecodeError en Windows con locale cp1252
    SQLALCHEMY_ENGINES = {
        'default': {
            'url': URL.create(
                drivername="postgresql",
                username=os.getenv('DB_USER', 'postgres'),
                password=os.getenv('DB_PASSWORD', 'postgres'),
                host=os.getenv('DB_HOST', 'localhost'),  
                port=int(os.getenv('DB_PORT', '5432')),
                database=os.getenv('DB_NAME', 'chatbot_db')
            ),
            'client_encoding': 'utf8'
        }
    }


class TestingConfig(Config):
    TESTING = True
    # La URL la fija tests/conftest.py antes de importar la app: una base efímera
    # creada para la sesión de pytest, o la indicada en TEST_DATABASE_URL.
    SQLALCHEMY_ENGINES = {
        'default': os.getenv('TEST_DATABASE_URL', 'postgresql://sin-base-de-pruebas.invalid/test')
    }
    # Valores fijos: los tests no dependen del .env ni llaman a un n8n real.
    N8N_WEBHOOK_ASK = 'http://n8n.invalid/webhook/chatbot-unlp'
    N8N_TIMEOUT_SECONDS = 90.0
    CORS_ALLOWED_ORIGINS = ['http://localhost:4200']


class ProductionConfig(Config):
    DEBUG = False


# Diccionario para mapear nombres de configuración a clases
config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
}