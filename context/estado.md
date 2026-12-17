# Estado del proyecto

- **Actualizado:** 2026-12-17T19:00-03:00
- **Entrega del MVP:** 2026-12-18 por la tarde, presentada en local (D-003).

<!-- Punto de entrada para retomar el trabajo sin el historial del chat. Mantenlo corto: es una foto del presente, no un historial (para eso está git). Lo actualiza el agente al cerrar trabajo relevante. -->

## Retomar sin historial

1. Lee este archivo y `AGENTS.md`.
2. Revisa `git status` y `git log -n 5 --oneline`.
3. Lee solo las specs y decisiones enlazadas abajo que correspondan a la tarea.

## Estado actual

- **Rama de trabajo:** `frontend`, con `dev` ya integrado (conversaciones RF 07 a RF 11 y título automático). El código de WhatsApp está eliminado. `pytest` corre sobre un PostgreSQL efímero (`backend-flask/tests/conftest.py`, D-007).
- **Frontend** (Angular 22 + Ionic 9): es un punto de partida desactualizado. Solo funciona contra `backend-falso` y no cumple D-004 ni D-005: le faltan el widget, la identidad visual, la persistencia, cancelar y Markdown. Hay que rehacerlo.
- **API de chat:** implementada en `backend-flask` según `specs/backend-api-chat.md` (`/api/v1/chat`: enviar, recuperar, cancelar), con tests (`pytest`: 53 pasan). Falta la integración manual con `docker compose up` y n8n real.
- **Documentación:** decisiones D-001 a D-008 en `context/decisiones.md`; referencias (SRS, identidad visual, mockups, trazabilidad) en `context/referencias/`.
- **Taiga:** proyecto `TTPS` (ID 1814508, slug `nicolasrodrigocitro-ttps`). Hay 20 historias con etiquetas de capa (D-006). La tabla historia ↔ RF ↔ mockups está en `referencias/trazabilidad.md`.

## En curso

- **Backlog de Taiga coordinado (2026-12-17):** hay comentarios con cambios propuestos en las US #2 a #13, historias nuevas #14 a #20 y la plantilla en la wiki (`plantilla-historia-de-usuario`). Ya se aplicaron a las descripciones de las US #3, #4 y #5 (con la etiqueta `backend` en la #5), salvo los textos corregidos de los escenarios 2 y 4 de la US #3. Falta revisar el resto, archivar la US #1 y decidir si se unifican las US #12 y #13.

## Siguiente paso

1. Probar la API de chat con `docker compose up` (variables `N8N_TIMEOUT_SECONDS` y `CORS_ALLOWED_ORIGINS` en `.env`; reimportar el workflow v9.1 en n8n) y rehacer el frontend contra ella.
2. Implementar en el orden de prioridades de D-003. Cuando la API real sea estable, eliminar `backend-falso/` (D-007).

## Pendientes fuera del MVP (D-003)

- Preguntas frecuentes: listado y consulta en el chat, y gestión desde el backoffice.
- Ajustes del backoffice.
- Caso "sin información" (escenario 3 de la US #3): necesita que n8n devuelva una respuesta con estructura (`{estado, respuesta}`).
- Marcar como inactiva en el backend una conversación que el usuario eliminó (D-005).
- RNF 03: credenciales, URLs y token del webhook en variables de entorno (importante después del MVP).
- Datos personales escritos por el estudiante en sus consultas.
- Pasar a Flask el manejo del contexto de la conversación (recomendado en D-005; el equipo lo está discutiendo).

## Problemas conocidos

- **Bug en `dev`:** `conversation_controller.view` lee `conversacion.mensajes` antes de comprobar si la conversación existe, así que con un UUID inexistente devuelve un error 500 (US #11).
- **Workflow n8n v9.1:** tiene una URL de ngrok vieja (en la rama del chat de n8n, no en el webhook que usa Flask). La memoria ya está en `contextWindowLength: 10` en el archivo, pero hay que reimportarlo en n8n.
- **Frontend sin verificar:** no se pudo compilar ni probar porque `node` no arrancaba en esta máquina (falta `libsimdjson.so.37`). Probablemente fallan `chat.page.spec.ts` y `alert-service.spec.ts`.
- **`.agents/`, `.claude/` y `context/` ignorados en `dev`:** el `.gitignore` de `dev` los excluye. En `frontend` ya está corregido (D-007); llega a `dev` con el PR de `frontend`. Al resolver ese PR, conservar el `.gitignore` de `frontend`.
- **Permisos del rol "AGENT" en Taiga:** puede editar páginas de la wiki y borrar enlaces, lo que D-001 no permite. Un administrador tiene que quitar esos permisos.
