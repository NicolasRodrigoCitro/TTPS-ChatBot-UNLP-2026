# Estado del proyecto

- **Actualizado:** 2026-12-24T17:55-03:00
- **Entrega del MVP:** 2026-12-18 por la tarde, presentada en local (D-003).

<!-- Punto de entrada para retomar el trabajo sin el historial del chat. Mantenlo corto: es una foto del presente, no un historial (para eso está git). Lo actualiza el agente al cerrar trabajo relevante. -->

## Retomar sin historial

1. Lee este archivo y `AGENTS.md`.
2. Revisa `git status` y `git log -n 5 --oneline`.
3. Lee solo las specs y decisiones enlazadas abajo que correspondan a la tarea.

## Estado actual

- **Ramas:** `dev` ya incluye el trabajo de `frontend` y el soporte de GPU del compose. `fix/agente-contexto-y-tokens` tiene D-018 a D-020 y falta su PR a `dev`. `feature/faq` solo tiene la spec. `fix/llm-gpu-cuda`: perfiles `llm` y `llm-gpu` (D-021), hechos a partir de `fix/agente-contexto-y-tokens`; falta probarlos en la GPU. El código de WhatsApp está eliminado. `pytest` corre sobre un PostgreSQL efímero (`backend-flask/tests/conftest.py`, D-007).
- **Frontend** (Angular 22 + Ionic 9, sin `zone.js`): rehecho contra la API real según `specs/frontend-chat.md`, incremento 1 (enviar, procesando, cancelar, errores con Reintentar, recuperación por ID en `localStorage` con 24 h, nueva conversación con baja lógica, Markdown con `marked`). `lint`, `test` (65) y `build` pasan. Pedro lo probó en el navegador contra `docker compose --profile llm up` (2026-12-17): envío, cancelar, recarga con recuperación, nueva conversación, n8n caído con Reintentar, cruz para quitar advertencias y campo gris durante la consulta. **Incremento 1 terminado.** Se eliminó el código del mock y de preguntas frecuentes (D-009).
- **Incremento 2 (botón flotante y widget, D-010):** terminado y probado por Pedro en el navegador (2026-12-17): página de prueba en `''`, `AssistantLauncherComponent` en `AppComponent`, widget en escritorio y pantalla completa en móvil (ancho < 768 o alto < 560), minimizar, aviso de conversación en curso, recuperación al cargar. `lint`, `test` (76) y `build` pasan; revisado con `reviewer`.
- **Ajustes (D-011), commit `a6ee1f8`:** aviso breve del botón flotante, pantalla completa en escritorio y animaciones sutiles. `lint`, `test` (80) y `build` pasan; falta confirmar la prueba en el navegador (lista en la spec, "Ajustes del incremento 2").
- **Incremento 3:** cerrado solo con la pantalla completa. La pestaña propia se implementó (`67056c6`, D-012) y se eliminó por sus limitaciones (D-013): el código volvió al estado de `b9ae220`.
- **Incremento 4 (identidad visual, D-014):** implementado según `specs/frontend-chat.md` ("Incremento 4"). Los estilos del asistente están en `src/theme/assistant.scss`. `lint`, `test` (89) y `build` pasan; falta la prueba de Pedro en el navegador, pantalla por pantalla contra los mockups (lista en la spec). Ajuste del 2026-12-18 (D-015): aviso de respuesta sin ver al minimizar, punto blanco solo en ese caso, y hover del cuadrado de Cancelar.
- **API de chat:** implementada en `backend-flask` según `specs/backend-api-chat.md` (`/api/v1/chat`: enviar, recuperar, cancelar y cerrar), con tests (`pytest`: 58 pasan, incluido el del backoffice). Con `docker compose up` y n8n real se probaron el envío y la segunda consulta en la misma conversación (2026-12-17); el resto de las pruebas (`curl`: validaciones, CORS, cancelar, n8n caído, tiempo agotado) queda para después del frontend.
- **Documentación:** decisiones D-001 a D-022 en `context/decisiones.md`; referencias (SRS, identidad visual, mockups, trazabilidad) en `context/referencias/`.
- **Taiga:** proyecto `TTPS` (ID 1814508, slug `nicolasrodrigocitro-ttps`). Hay 20 historias con etiquetas de capa (D-006). La tabla historia ↔ RF ↔ mockups está en `referencias/trazabilidad.md`.

## En curso

- **Salvaguarda del agente (D-022, 2026-12-24):** el agente inventaba datos desde la segunda consulta porque no volvía a usar herramientas. Corregido en `chatbot_unlp_v9.3.json`, que es el workflow activo. Publicado en n8n; en la primera prueba la salvaguarda descartó un final inventado y el reintento respondió bien. Después se corrigió `consultar_materia` para que entregue solo el final más reciente: publicado en n8n y probado con A1, A2 e I6. B2, H1 e I1 aprobados (3 de 3); **I2 e I3 fallan** (`specs/agente-casos-prueba.md`). El 2026-12-25 se corrigió la salvaguarda (ya no acepta el listado de títulos como respaldo), se amplió a 90 s la espera de `buscar_en_documentos` y `ollama-init` carga también el modelo de embeddings. El **agente 3.1** se probó en una copia sin publicar (`PRUEBA agente 3.1`) y usó herramientas en la mayoría de los segundos turnos sin reintento. **Falta:** decidir el paso al 3.1 y, con él, ajustar el historial para CPU (contexto de 4096) y que `buscar_en_documentos` repita la búsqueda sin filtro si el modelo inventa un `document_id`; y cerrar los límites de la GPU (con 8192 de contexto: 100% GPU y 3816 de 6144 MiB en uso). En `.env` y `.env.example`, quitar las dos variables eliminadas (la del token de embeddings y la del webhook de PDF).

- **Agente de n8n y documentos (D-018, 2026-12-19):** herramientas compactas, `consultar_materia` con detección de ambigüedad, prompt más corto, `numPredict`/`keepAlive`, memoria de 4; en Flask, búsqueda limitada y sin repetidos, prefijos de embeddings de nomic y rechazo de contenido repetido al subir. Aplicado en `chatbot_unlp_v9.2.json` y en el backend (`pytest`: 74 pasan; herramientas probadas contra las APIs reales). El 2026-12-23 se sumó D-020: modelo sin razonamiento, `numPredict` 768, fecha actual y correcciones en `consultar_planes` y `consultar_materia`. Continúa en `chatbot_unlp_v9.3.json` (D-022). **Falta:** volver a cargar los documentos y revisar huérfanos con `qdrant-orphans`. Análisis: `reportes/2026-12-19-agente-contexto-y-tokens.md`.

- **Backlog de Taiga coordinado (2026-12-17):** hay comentarios con cambios propuestos en las US #2 a #13, historias nuevas #14 a #20 y la plantilla en la wiki (`plantilla-historia-de-usuario`). Ya se aplicaron a las descripciones de las US #3, #4 y #5 (con la etiqueta `backend` en la #5), salvo los textos corregidos de los escenarios 2 y 4 de la US #3. Falta revisar el resto, archivar la US #1 y decidir si se unifican las US #12 y #13.

## Siguiente paso

1. Cerrar `fix/agente-contexto-y-tokens` (lo que falta está en "En curso") y hacer su PR a `dev`. Después, probar `llm-gpu` en la RTX 2060 (`ollama ps`, tiempos y casos de prueba), ajustar los límites y hacer el PR de `fix/llm-gpu-cuda`. Comentar en el issue #21 que pasó la prueba (el estado lo cambia Pedro).
2. `docker-compose.yml`: `OLLAMA_URL` ya usa `http://ollama:11434` por defecto; falta la Base URL de la credencial de n8n en una instalación nueva (ver "Problemas conocidos").
3. Propuestas de cambio comentadas en Taiga (2026-12-17) en las US #10 (textos del aviso, "siempre visible", aviso breve, pantalla completa) y #15 (texto en móvil, recuperación al cargar la página), según D-010 y D-011: falta que una persona actualice las descripciones. Confirmar en el navegador los ajustes de D-011.
4. Probar en el navegador el incremento 4 (lista "Prueba en el navegador" de la spec). La propuesta de D-013 ya está comentada en la US #10 (2026-12-17): escenario 4, regla 2 y el botón "abrir en pestaña" del escenario 1 quedan fuera del MVP; falta que una persona actualice la descripción.
5. Con el MVP estable: retomar preguntas frecuentes (D-009). `backend-falso/` ya se eliminó (2026-12-18, pedido de Pedro; D-007.5).

## Pendientes fuera del MVP (D-003)

- Preguntas frecuentes: listado y consulta en el chat, y gestión desde el backoffice.
- Ajustes del backoffice.
- Caso "sin información" (escenario 3 de la US #3): necesita que n8n devuelva una respuesta con estructura (`{estado, respuesta}`).
- RNF 03: credenciales, URLs y token del webhook en variables de entorno (importante después del MVP).
- Datos personales escritos por el estudiante en sus consultas.
- Pasar a Flask el manejo del contexto de la conversación (recomendado en D-005; el equipo lo está discutiendo).

## Problemas conocidos

- **El agente exponía detalles internos** (capa `ia`, issue #21 en Taiga): ajustados el prompt, `numCtx` 4096 (antes 2048, se truncaba el contexto), `temperature` 0.2 y los errores de tres herramientas, en n8n (publicado por MCP) y en `chatbot_unlp_v9.2.json`. Pedro lo probó el 2026-12-17 y funciona. Eso fue con `llama3.2` (3B); con el modelo de D-020 hay que repetir la prueba (casos H1 a H5). Las causas de las demoras (contexto, tokens y modelo descargado) y lo aplicado están en D-018.
- **Ollama con el perfil `llm`:** n8n no llegaba a `host.docker.internal:11434` (tiempo de conexión agotado, probablemente el firewall del host). Se resolvió cambiando la Base URL de la credencial "Ollama account" de n8n a `http://ollama:11434`, y `OLLAMA_URL` en el `.env` (lo usa Flask para embeddings). `docker-compose.yml` ya usa `http://ollama:11434` por defecto para Flask; la credencial de n8n se configura a mano en una instalación nueva.
- **Backoffice, estado de los mensajes:** corregido en `frontend` (`conversation/view.html` mostraba siempre "OK" porque leía `conversacion.estado`, que no existe; ahora usa el estado de cada mensaje).
- **Bug en `dev`:** `conversation_controller.view` lee `conversacion.mensajes` antes de comprobar si la conversación existe, así que con un UUID inexistente devuelve un error 500 (US #11).
- **npm en el sandbox del agente:** la caché `~/.npm` es de solo lectura; usar `npm_config_cache=$TMPDIR/npm-cache`.
- **Permisos del rol "AGENT" en Taiga:** puede editar páginas de la wiki y borrar enlaces, lo que D-001 no permite. Un administrador tiene que quitar esos permisos.
