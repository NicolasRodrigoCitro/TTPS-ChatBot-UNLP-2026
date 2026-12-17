# Estado del proyecto

- **Actualizado:** 2026-12-17T23:00-03:00
- **Entrega del MVP:** 2026-12-18 por la tarde, presentada en local (D-003).

<!-- Punto de entrada para retomar el trabajo sin el historial del chat. Mantenlo corto: es una foto del presente, no un historial (para eso está git). Lo actualiza el agente al cerrar trabajo relevante. -->

## Retomar sin historial

1. Lee este archivo y `AGENTS.md`.
2. Revisa `git status` y `git log -n 5 --oneline`.
3. Lee solo las specs y decisiones enlazadas abajo que correspondan a la tarea.

## Estado actual

- **Rama de trabajo:** `frontend`, con `dev` ya integrado (conversaciones RF 07 a RF 11 y título automático). El código de WhatsApp está eliminado. `pytest` corre sobre un PostgreSQL efímero (`backend-flask/tests/conftest.py`, D-007).
- **Frontend** (Angular 22 + Ionic 9, sin `zone.js`): rehecho contra la API real según `specs/frontend-chat.md`, incremento 1 (enviar, procesando, cancelar, errores con Reintentar, recuperación por ID en `localStorage` con 24 h, nueva conversación con baja lógica, Markdown con `marked`). `lint`, `test` (65) y `build` pasan; Pedro lo probó en el navegador contra `docker compose up` (falta probar la cruz para quitar advertencias, agregada después). Se eliminó el código del mock y de preguntas frecuentes (D-009).
- **API de chat:** implementada en `backend-flask` según `specs/backend-api-chat.md` (`/api/v1/chat`: enviar, recuperar, cancelar y cerrar), con tests (`pytest`: 57 pasan). Con `docker compose up` y n8n real se probaron el envío y la segunda consulta en la misma conversación (2026-12-17); el resto de las pruebas (`curl`: validaciones, CORS, cancelar, n8n caído, tiempo agotado) queda para después del frontend.
- **Documentación:** decisiones D-001 a D-009 en `context/decisiones.md`; referencias (SRS, identidad visual, mockups, trazabilidad) en `context/referencias/`.
- **Taiga:** proyecto `TTPS` (ID 1814508, slug `nicolasrodrigocitro-ttps`). Hay 20 historias con etiquetas de capa (D-006). La tabla historia ↔ RF ↔ mockups está en `referencias/trazabilidad.md`.

## En curso

- **Backlog de Taiga coordinado (2026-12-17):** hay comentarios con cambios propuestos en las US #2 a #13, historias nuevas #14 a #20 y la plantilla en la wiki (`plantilla-historia-de-usuario`). Ya se aplicaron a las descripciones de las US #3, #4 y #5 (con la etiqueta `backend` en la #5), salvo los textos corregidos de los escenarios 2 y 4 de la US #3. Falta revisar el resto, archivar la US #1 y decidir si se unifican las US #12 y #13.

## Siguiente paso

1. Probar en el navegador la cruz para quitar advertencias y el campo gris durante la consulta. Con Ollama levantado, probar el agente con los criterios del issue #21 ("Tenes información de objetos 1?", "Finales de objetos 1?").
2. Incrementos 2 a 4 de `specs/frontend-chat.md` (botón flotante y widget; pantalla completa y pestaña; identidad visual), en el orden de D-003.
3. Con el MVP estable: eliminar `backend-falso/` (D-007) y retomar preguntas frecuentes (D-009).

## Pendientes fuera del MVP (D-003)

- Preguntas frecuentes: listado y consulta en el chat, y gestión desde el backoffice.
- Ajustes del backoffice.
- Caso "sin información" (escenario 3 de la US #3): necesita que n8n devuelva una respuesta con estructura (`{estado, respuesta}`).
- RNF 03: credenciales, URLs y token del webhook en variables de entorno (importante después del MVP).
- Datos personales escritos por el estudiante en sus consultas.
- Pasar a Flask el manejo del contexto de la conversación (recomendado en D-005; el equipo lo está discutiendo).

## Problemas conocidos

- **El agente exponía detalles internos** (capa `ia`, issue #21 en Taiga): ajustados el prompt, `numCtx` 8192 (antes 2048, se truncaba el contexto), `temperature` 0.2 y los errores de tres herramientas, en n8n (publicado por MCP) y en `chatbot_unlp_v9.2.json`. **Sin probar:** Ollama no estaba levantado. Limitante conocida: `llama3.2` (3B) por el hardware; los ajustes reducen el problema pero no lo eliminan.

- **Respuestas del agente:** ante "¿Y la de finales?" respondió que la herramienta `consultar_cartelera_materia` "no está disponible". Es del workflow o del modelo (capa `ia`), no de la API; falta revisar la ejecución en n8n.
- **Backoffice, estado de los mensajes:** corregido en `frontend` (`conversation/view.html` mostraba siempre "OK" porque leía `conversacion.estado`, que no existe; ahora usa el estado de cada mensaje).
- **Bug en `dev`:** `conversation_controller.view` lee `conversacion.mensajes` antes de comprobar si la conversación existe, así que con un UUID inexistente devuelve un error 500 (US #11).
- **Workflow n8n (v9.2, antes v9.1):** tiene una URL de ngrok vieja (en la rama del chat de n8n, no en el webhook que usa Flask). La memoria ya está en `contextWindowLength: 10` en el archivo, pero hay que reimportarlo en n8n.
- **npm en el sandbox del agente:** la caché `~/.npm` es de solo lectura; usar `npm_config_cache=$TMPDIR/npm-cache`.
- **`.agents/`, `.claude/` y `context/` ignorados en `dev`:** el `.gitignore` de `dev` los excluye. En `frontend` ya está corregido (D-007); llega a `dev` con el PR de `frontend`. Al resolver ese PR, conservar el `.gitignore` de `frontend`.
- **Permisos del rol "AGENT" en Taiga:** puede editar páginas de la wiki y borrar enlaces, lo que D-001 no permite. Un administrador tiene que quitar esos permisos.
