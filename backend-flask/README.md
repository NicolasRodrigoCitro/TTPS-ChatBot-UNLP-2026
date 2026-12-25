# Backend Flask

Backoffice para administradores y API interna del sistema: autenticación, administradores, carga de documentos (fragmentado, embeddings e indexado en Qdrant), conversaciones (RF 07 a RF 11), estado de servicios y modo pausa. También la API pública de chat para el frontend (contrato en [`context/specs/backend-api-chat.md`](../context/specs/backend-api-chat.md)).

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

## Documentos en Qdrant

`reset-db` borra la tabla de documentos pero no la colección `docs` de Qdrant. Los fragmentos que quedan sin documento ("huérfanos") siguen apareciendo en las búsquedas del agente, y un documento nuevo puede recibir el mismo `document_id`.

Para listarlos (solo lee; también marca los `document_id` cuyo título indexado no coincide con el de la base, que suelen ser chunks anteriores a un reinicio de la base con un id reutilizado):

```bash
docker compose exec flask flask --app app.py qdrant-orphans
```

Borrar los fragmentos de un `document_id` es destructivo y lo ejecuta una persona, después de revisar el listado:

```bash
curl -X POST "http://localhost:6333/collections/docs/points/delete?wait=true" \
  -H "Content-Type: application/json" \
  -d '{"filter": {"must": [{"key": "metadata.document_id", "match": {"value": ID}}]}}'
```

Al subir un documento, el backoffice rechaza el contenido que ya está indexado (huella del texto en `metadata.content_fingerprint` y comparación de los fragmentos más largos), y la búsqueda descarta los fragmentos con el mismo texto (`src/utils/document_dedup.py`). Una versión nueva muy parecida a la anterior (por ejemplo, la propuesta del año siguiente con las mismas secciones largas) también se rechaza: hay que eliminar antes la anterior.
