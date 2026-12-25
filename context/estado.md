# Estado del proyecto

- **Actualizado:** 2026-12-25T20:00-03:00
- **Entrega del MVP:** 2026-12-18 por la tarde, presentada en local (D-003).

<!-- Punto de entrada para retomar el trabajo sin el historial del chat. Mantenlo corto: es una foto del presente, no un historial (para eso está git). Lo actualiza el agente al cerrar trabajo relevante. -->

## Retomar sin historial

1. Lee este archivo y `AGENTS.md`.
2. Revisa `git status` y `git log -n 5 --oneline`.
3. Lee solo las specs y decisiones enlazadas abajo que correspondan a la tarea.

## Estado actual

- **Ramas:** `dev` incluye todo el MVP y el trabajo del agente (D-018 a D-023). `feature/faq` solo suma la spec de preguntas frecuentes (`specs/faq.md`) y quedó atrás de `dev`.
- **Frontend:** chat contra la API real, botón flotante, widget, pantalla completa, móvil e identidad visual (`specs/frontend-chat.md`). `lint` y `test` (89) pasan (2026-12-25).
- **API de chat:** `/api/v1/chat`, enviar, recuperar, cancelar y cerrar (`specs/backend-api-chat.md`). `pytest`: 73 pasan (2026-12-25).
- **Agente:** `chatbot_unlp_v9.3.json`, publicado en n8n y probado en GPU (RTX 2060). Resultados en `specs/agente-casos-prueba.md`.
- **Taiga:** 19 historias (#2 a #11, #13 a #20 y #22), ninguna cerrada. La relación con los RF y los mockups está en `referencias/trazabilidad.md`.

## Siguiente paso

1. Recrear los contenedores para que `ollama-init` cargue también los embeddings, y quitar de `.env` y `.env.example` las variables eliminadas en D-022 (`N8N_WEBHOOK_PDF` y `HUGGINGFACE_API_TOKEN`).
2. Volver a cargar los documentos desde el backoffice (D-018) y revisar los huérfanos con `qdrant-orphans`.
3. `feature/faq`: actualizarla con `dev` e implementar la spec (D-016). Después, Alembic y el despliegue unificado (D-017).

## Sin probar

- **Agente:** perfil `llm` (CPU), donde un historial lleno puede superar el contexto (D-023), y los casos que lista `specs/agente-casos-prueba.md`.
- **Frontend, en el navegador:** ajustes de D-011, identidad visual (D-014) y aviso de respuesta sin ver (D-015). Las listas están en la spec.
- **API de chat, con el sistema levantado:** validaciones, CORS y tiempo agotado con `curl`.

## Pendientes

- **Taiga** (los aplica una persona, D-001): en la US #10 siguen la pestaña propia (regla 2, escenario 1 y escenario 4; D-013) y el texto del aviso en móvil, que también está en la US #15 (D-010); en la US #3, la regla 2 dice 90 y 100 s, y hoy son 350 y 360 (D-019). Releer las US #2, #4 y #11: las notas de `referencias/trazabilidad.md` son del 2026-12-17.
- **Fuera del MVP (D-003):** ajustes del backoffice; caso "sin información" (US #3 esc. 3, necesita que n8n devuelva `{estado, respuesta}`); datos personales escritos por el estudiante; pasar a Flask el contexto de la conversación (D-005).
- **RNF 03 (US #20):** `admin123` sigue escrita en `core/database.py` y `docker-compose.yml`; también hay URLs fijas en las herramientas de n8n y en `utils/embeddings.py`, y el webhook de n8n no pide autenticación.

## Problemas conocidos

- **Cancelar una consulta lenta (US #14):** la cancelación vence a los 300 s (`RequestRegistry` en `chat_service.py`), pero Flask espera a n8n hasta 350 (D-019). Una respuesta que llega en ese margen se guarda como si no se hubiera cancelado. Se arregla con un vencimiento mayor que `N8N_TIMEOUT_SECONDS`.
- **Backoffice:** `conversation_controller.view` lee `conversacion.mensajes` antes de comprobar si la conversación existe: con un UUID inexistente devuelve un error 500 (US #11).
- **Modelo de embeddings:** Flask lee `OLLAMA_EMBED_MODEL`, pero Compose y `.env.example` definen `OLLAMA_EMBEDDING_MODEL`. Cambiar esa variable no cambia el modelo que usa Flask.
- **Herramientas del agente:** el calendario de la API es de 2024 y le falta parte de la sección de ingreso; los fragmentos de un documento pueden mezclar cuatrimestres; "posgrado" no encuentra "Postgrado"; "java" solo devuelve JavaScript; las novedades muestran `&ordf;`.
- **npm en el sandbox del agente:** la caché `~/.npm` es de solo lectura; usar `npm_config_cache=$TMPDIR/npm-cache`.
- **Rol "Agente" en Taiga:** puede editar páginas de la wiki y borrar enlaces, lo que D-001 no permite. Un administrador tiene que quitar esos permisos.
