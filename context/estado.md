# Estado del proyecto

- **Actualizado:** 2026-12-30T22:30-03:00
- **Entrega del MVP:** 2026-12-18 por la tarde, presentada en local (D-003).

<!-- Punto de entrada para retomar el trabajo sin el historial del chat. Mantenlo corto: es una foto del presente, no un historial (para eso está git). Lo actualiza el agente al cerrar trabajo relevante. -->

## Retomar sin historial

1. Lee este archivo y `AGENTS.md`.
2. Revisa `git status` y `git log -n 5 --oneline`.
3. Lee solo las specs y decisiones enlazadas abajo que correspondan a la tarea.

## Estado actual

- **Ramas:** `dev` incluye todo el MVP y el trabajo del agente (D-018 a D-024). `feature/faq` suma las preguntas frecuentes (`specs/faq.md`, D-016, D-026 y D-027): etapas 1 (modelo, API y contexto para n8n), 2 (backoffice, rehecho en D-027), 3 (chat) y 4 (sugerencias) de 4.
- **Frontend:** chat contra la API real, botón flotante, widget, pantalla completa, móvil e identidad visual (`specs/frontend-chat.md`). `lint` y `test` (89) pasan (2026-12-25); en `feature/faq`, 115 con las preguntas frecuentes (2026-12-29).
- **API de chat:** `/api/v1/chat`, enviar, recuperar, cancelar y cerrar (`specs/backend-api-chat.md`). En `feature/faq`, además, preguntas frecuentes y `faq_id`. `pytest`: 150 pasan (2026-12-29); en `feature/faq`, 234 (2026-12-30).
- **Agente:** `chatbot_unlp_v9.3.json`, publicado en n8n (2026-12-28) y probado en GPU (RTX 2060). Con el contexto de la pregunta frecuente (D-026), publicado el 2026-12-29 y corregido el 2026-12-30: la versión publicada recibe `faq`, pero Flask solo lo envía desde `feature/faq`. Los documentos están recargados y sin huérfanos. Resultados en `specs/agente-casos-prueba.md`.
- **Taiga:** 20 historias (#2 a #11, #13 a #20, #22 y #23), ninguna cerrada. La relación con los RF y los mockups está en `referencias/trazabilidad.md`.

## Siguiente paso

1. **Publicar en n8n el borrador** en el que el reintento busca en los documentos (`specs/faq.md`, Cierre) y volver a pedir la respuesta propuesta desde el backoffice. "Preguntar sobre esto" ya se probó en el chat (2026-12-30).
2. En `feature/faq`, las 4 etapas están implementadas. Para probarlas con el sistema levantado:
   - reconstruir Flask (dependencia `numpy` declarada) y volver a ejecutar `create-faq-tables`, que agrega `faqs.fecha_eliminacion` (sin ella fallan el backoffice, `GET /faqs` y `/ask`);
   - calibrar el umbral de las sugerencias con `scripts/calibrar_sugerencias_faq.py`;
   - probar en el navegador el backoffice rehecho (D-027), el chat y las sugerencias (ver "Sin probar").
3. Después, Alembic y el despliegue unificado (D-017).

## Sin probar

- **Agente:** perfil `llm` (CPU), donde un historial lleno puede superar el contexto (D-023).
- **Frontend, en el navegador:** ajustes de D-011, identidad visual (D-014) y aviso de respuesta sin ver (D-015). Las listas están en la spec.
- **Preguntas frecuentes, en el navegador** (`feature/faq`): el backoffice rehecho (panel, selección, modales; `specs/faq.md`, Cierre), todo el chat (`frontend-chat.md`, "Sin probar", punto 10) y las sugerencias (`specs/faq.md`, Cierre, etapa 4).
- **API de chat, con el sistema levantado:** validaciones, CORS y tiempo agotado con `curl`.

## Pendientes

- **Taiga** (los aplica una persona, D-001): en la US #10 siguen la pestaña propia (regla 2, escenario 1 y escenario 4; D-013) y el texto del aviso en móvil, que también está en la US #15 (D-010); en la US #3, la regla 2 dice 90 y 100 s, y hoy son 350 y 360 (D-019); en las US #18 y #19, los cambios de D-016 (propuestos en sus comentarios); en las US #19 y #22, los de D-027 (propuestos en sus comentarios del 2026-12-30).
- **Fuera del MVP (D-003):** ajustes del backoffice; caso "sin información" (US #3 esc. 3, necesita que n8n devuelva `{estado, respuesta}`); datos personales escritos por el estudiante; pasar a Flask el contexto de la conversación (D-005).
- **Mejora a futuro, para conversar con el cliente:** que Flask maneje el contexto de la conversación y que el estudiante pueda elegir qué mensajes anteriores se usan, con "Responder a" (D-025, postergada).
- **RNF 03 (US #20):** `admin123` sigue escrita en `core/database.py` y `docker-compose.yml`; también hay URLs fijas en las herramientas de n8n y en `utils/embeddings.py`, y el webhook de n8n no pide autenticación. Además, ningún formulario del backoffice tiene protección CSRF (usuarios, documentos, preguntas frecuentes).
- **Para el despliegue unificado (D-017):** verificar que el webhook de n8n quede cerrado a la red interna de Docker o pida autenticación (un encabezado que envíe Flask). Hoy su puerto está publicado en el host y cualquiera que llegue a él puede enviar un `faq` falso, que el agente toma como información oficial (D-026).

## Problemas conocidos

- **Backoffice:** `conversation_controller.view` lee `conversacion.mensajes` antes de comprobar si la conversación existe: con un UUID inexistente devuelve un error 500. Además, falta el botón de favorita en el detalle (US #11).
- **Modelo de embeddings:** Flask lee `OLLAMA_EMBED_MODEL`, pero Compose y `.env.example` definen `OLLAMA_EMBEDDING_MODEL`. Cambiar esa variable no cambia el modelo que usa Flask.
- **Herramientas del agente:** el calendario de la API es de 2024 y le falta parte de la sección de ingreso; los feriados de Ingeniería se cortan en junio; los fragmentos de un documento pueden mezclar cuatrimestres; "posgrado" no encuentra "Postgrado"; "java" solo devuelve JavaScript.
- **npm en el sandbox del agente:** la caché `~/.npm` es de solo lectura; usar `npm_config_cache=$TMPDIR/npm-cache`.
- **Rol "Agente" en Taiga:** puede editar páginas de la wiki y borrar enlaces, lo que D-001 no permite. Un administrador tiene que quitar esos permisos.
