# Backend Flask

Backoffice para administradores y API interna del sistema: autenticación, administradores, carga de documentos (fragmentado, embeddings e indexado en Qdrant), conversaciones (RF 07 a RF 11), preguntas frecuentes y sus sugerencias, estado de servicios y modo pausa. También la API pública de chat para el frontend (contrato en [`context/specs/backend-api-chat.md`](../context/specs/backend-api-chat.md)).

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

El modelo no conoce los documentos de la Facultad y no entran enteros en su contexto. Qdrant permite buscar por significado los pocos fragmentos que sirven para cada pregunta. Cada documento se guarda en tres lugares:

| Lugar | Contenido |
|---|---|
| `data/` | El archivo original |
| PostgreSQL (`documents`) | Id, título (obligatorio y único), descripción y ruta del archivo |
| Qdrant (colección `docs`) | Los fragmentos del texto, cada uno con su embedding (un vector de 768 números que representa su significado), el `document_id` y el título |

- **Carga:** `pdf_chunker.py` divide el PDF por secciones, en fragmentos de unos 1500 caracteres; `embeddings.py` pide los vectores a Ollama y `qdrant_service.py` los guarda. Solo se indexan los PDF: los demás formatos figuran en el listado, pero el agente no puede buscar en su contenido.
- **Consulta:** la herramienta `buscar_en_documentos` de n8n llama a `/document/api/search`. Flask calcula el embedding de la pregunta, Qdrant devuelve los fragmentos más parecidos, Flask los reordena y el agente usa hasta tres.
- **Revisión:** en el listado de documentos, "Ver fragmentos" muestra el texto indexado, para comprobar si el PDF se leyó bien.

### Fragmentos huérfanos

Son los que siguen en Qdrant aunque su documento ya no esté en PostgreSQL. La búsqueda no comprueba que el documento exista, así que el agente puede responder con información vieja. Aparecen al ejecutar `reset-db`, que no vacía Qdrant y además reinicia los ids (un documento nuevo puede recibir el `document_id` de fragmentos viejos), o si Qdrant falla al eliminar un documento.

Para listarlos (solo lee; también marca los `document_id` cuyo título indexado no coincide con el de la base, que suelen ser chunks anteriores a un reinicio de la base con un id reutilizado):

```bash
docker compose exec flask flask --app app.py qdrant-orphans
```

Borrar los fragmentos de un `document_id` es destructivo y lo ejecuta una persona, después de revisar el listado. Si un documento actual comparte ese id, también borra sus fragmentos: hay que volver a cargarlo.

```bash
curl -X POST "http://localhost:6333/collections/docs/points/delete?wait=true" \
  -H "Content-Type: application/json" \
  -d '{"filter": {"must": [{"key": "metadata.document_id", "match": {"value": ID}}]}}'
```

### Contenido repetido

Al subir un documento, el backoffice rechaza el contenido que ya está indexado (huella del texto en `metadata.content_fingerprint` y comparación de los fragmentos más largos), y la búsqueda descarta los fragmentos con el mismo texto (`src/utils/document_dedup.py`). Una versión nueva muy parecida a la anterior (por ejemplo, la propuesta del año siguiente con las mismas secciones largas) también se rechaza: hay que eliminar antes la anterior.

## Preguntas frecuentes

Spec: [`context/specs/faq.md`](../context/specs/faq.md). En una base nueva, `reset-db` crea también las tablas `faqs` y `faq_consultas`. En una base que ya existía las crea este comando, que no borra nada ni toca otras tablas. También agrega las columnas nuevas de `faqs` si faltan (D-027), así que conviene ejecutarlo tras actualizar.

```bash
docker compose exec flask flask --app app.py create-faq-tables
```

- **Backoffice:** sección "Preguntas frecuentes" (`/faq/`): panel de 6 posiciones, listado con selección múltiple, activar, desactivar y eliminar (lógico).
- **Sugerencias** (US #22): se activan en "Pausa del sistema" y se piden en "Preguntas frecuentes → Sugerencias". Agrupan las consultas de un rango con embeddings de Ollama. Un grupo se sugiere si reúne consultas de al menos `FAQ_SUGGESTION_MIN_CONVERSATIONS` conversaciones (3). El umbral de similitud (`FAQ_SUGGESTION_SIMILARITY`, 0.80) se calibra con:

```bash
docker compose exec flask python scripts/calibrar_sugerencias_faq.py
```

La lista de malas palabras que excluyen una consulta está en `src/core/faq/malas_palabras.txt`.
