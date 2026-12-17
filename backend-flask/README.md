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
