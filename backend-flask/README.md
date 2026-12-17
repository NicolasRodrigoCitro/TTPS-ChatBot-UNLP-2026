# Backend Flask

Backoffice para administradores y API interna del sistema: autenticación, administradores, carga de documentos (fragmentado, embeddings e indexado en Qdrant), conversaciones (RF 07 a RF 11), estado de servicios y modo pausa. La API de chat para el frontend se implementa en la US #16.

La documentación general (arquitectura, Docker, n8n, variables de entorno) está en el [README de la raíz](../README.md).

## Ejecutar en local

```bash
cd backend-flask
poetry install
poetry run python app.py   # http://localhost:5000
```

Necesita PostgreSQL y Qdrant: lo más simple es levantar todo con `docker compose up --build` desde la raíz.

## Tests

```bash
cd backend-flask
poetry run pytest
```

Los tests automatizados van en `tests/` (`test_*.py`). Los archivos de `scripts/` y los demás de `tests/` son scripts manuales de diagnóstico, no tests.

### Base de datos de los tests

Por defecto, `tests/conftest.py` crea un PostgreSQL **efímero** para cada ejecución:

- usa `initdb` y `pg_ctl` en un directorio temporal, escucha solo en `127.0.0.1` y se borra al terminar;
- no necesita Docker y no toca la base de desarrollo;
- cada test corre en una transacción que se revierte al terminar.

Necesitas los binarios de PostgreSQL. Si no están en el `PATH` (en Debian o Ubuntu suelen estar en `/usr/lib/postgresql/<versión>/bin`), indica su carpeta en `PG_BIN`.

Para usar otra base, por ejemplo la del contenedor de docker compose:

```bash
docker compose exec postgres createdb -U "$DB_USER" chatbot_test
TEST_DATABASE_URL="postgresql+psycopg2://USUARIO:CLAVE@localhost:5432/chatbot_test" poetry run pytest
```

El nombre de la base tiene que contener `test`, porque los tests borran y recrean sus tablas. No se usa SQLite: el esquema depende de tipos y funciones propios de PostgreSQL.
