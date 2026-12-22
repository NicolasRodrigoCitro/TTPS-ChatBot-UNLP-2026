# Preguntas frecuentes: chat, backoffice y sugerencias

- **Estado:** acordada (2026-12-19); falta implementar
- **Creada:** 2026-12-18T16:00-03:00 · **Actualizada:** 2026-12-19T20:00-03:00
- **Relacionado:** US #18, #19, #22 · D-016, D-017, D-003, D-004.3, D-005, D-009, D-014 · `specs/backend-api-chat.md`, `specs/frontend-chat.md` · rama `feature/faq`

## Objetivo

El estudiante ve hasta 6 preguntas frecuentes en el chat, consulta su respuesta al instante y puede seguir preguntando sobre ella. El administrador las gestiona en el backoffice y, con la función activada, recibe propuestas armadas a partir de las consultas reales, que revisa antes de publicar. Es una **propuesta para el cliente** (no tiene RF en el SRS): se construye en `feature/faq` sin afectar el MVP de `dev`.

## Contexto

- No hay código de preguntas frecuentes. El frontend viejo (`1ba421c`, `ec590f3`) apuntaba al mock y se borró en D-009: solo sirve de referencia visual.
- **Datos:** `Mensaje` (`autor`, `contenido`, `fecha_hora`, `conversacion_id`) guarda todas las consultas; `SystemConfig` con `get_config`/`set_config` (`core/config_service.py`) guarda la configuración del sistema (la usa la pausa, `system_controller.py`).
- **Esquema:** sin migraciones; `reset-db` hace `drop_all` + `create_all` y siembra datos (`core/database.py`).
- **Agente:** `agent_client.ask_agent(message, session_id)`; la memoria de n8n es `Simple Memory` (en memoria, `sessionId`, 10 mensajes): **no lee la base de Flask**.
- **Embeddings:** `utils/embeddings.py` (Hugging Face `multilingual-e5-large` o Ollama `nomic-embed-text`). `numpy` está disponible (transitiva de `qdrant-client`).
- **Backoffice:** patrón de `document_controller.py` (blueprint + `login_required` + Jinja + `flash`), barra lateral en `partials/_sidebar.html`.
- **Mockups:** `desktop-widget-Afaq` (hoja inferior en el widget), `desktop-expandido-*` (panel lateral), `mobile-faq`; chip en `identidad.md`.

## Requisitos y reglas

### Modelo

- `Faq`: `pregunta` (obligatoria, ≤ 200), `respuesta` (obligatoria, Markdown), `orden` (entero), `estado` ∈ {`BORRADOR`, `PUBLICADA`, `INACTIVA`}, `origen` ∈ {`MANUAL`, `SUGERIDA`}, fechas de creación y actualización.
- No se borra: se desactiva (`INACTIVA`).
- Máximo **6** publicadas: el backoffice no deja publicar una séptima (lo dice con un mensaje); la API devuelve igual como mucho 6, por orden.

### Chat (US #18)

- **Bienvenida** (D-016.4, reemplaza D-004.3): burbuja fija del asistente al inicio, no se guarda: "¡Hola! Soy el asistente virtual de la Facultad de Informática. Puedo ayudarte con consultas académicas e institucionales." + "Elige una pregunta frecuente o escribe la tuya." (la segunda línea solo si hay preguntas).
- Conversación vacía: lista; con mensajes: chips + "Ver todas" (hoja inferior en widget y móvil); pantalla completa en escritorio: panel lateral.
- Sin preguntas o con error al obtenerlas: no se muestra la sección; el chat funciona igual.
- **Elegir una pregunta** (cambia la regla 3 de la US #18; D-016.3): se registra en la conversación como un par pregunta/respuesta marcado como pregunta frecuente, sin consultar al modelo. Crea la conversación si no existe. Deshabilitado mientras se procesa una consulta.
- **Seguir preguntando:** si la última respuesta de la conversación es de una pregunta frecuente, Flask le agrega a la consulta siguiente, solo en lo que envía a n8n, el contexto "el estudiante leyó la pregunta frecuente «P», cuya respuesta oficial es «R»". Lo guardado en `Mensaje` es solo el texto del estudiante.

### API pública (se suma a `/api/v1/chat`, mismas reglas de errores y CORS)

- `GET /api/v1/chat/faqs` → `200 {"faqs": [{"id", "question", "answer"}]}` (publicadas, por orden, máx. 6).
- `POST /api/v1/chat/faqs/<id>/ask` con `{"conversation_id": uuid | null}` → `200` con la misma forma que el envío de mensajes (`conversation_id` y los dos mensajes). Errores: `404 faq_not_found` (inexistente o no publicada), `404 conversation_not_found`, `400` de validación.

### Backoffice (US #19)

- Sección "Preguntas frecuentes": listado (estado, origen, orden), crear, editar, publicar, desactivar. Pregunta y respuesta obligatorias.

### Sugerencias (US #22)

- Interruptor `faq_suggestions_enabled` en `SystemConfig`, desde la página de pausa; visible en el estado del sistema. Desactivado por defecto.
- **A pedido** del administrador, con un rango de fechas: se toman las consultas del estudiante, se filtran y se agrupan por similitud de embeddings. Sin modelo de lenguaje en este paso.
- **Filtros:** fuera las consultas de preguntas frecuentes, las < 10 caracteres, las que tienen patrones de datos personales (correo, DNI, teléfono, legajo) y las que tienen malas palabras (lista en un archivo).
- **Un grupo es frecuente** si reúne ≥ 3 conversaciones distintas (configurable). Se muestra con su cantidad, la consulta más representativa y hasta 5 ejemplos.
- Desde un grupo, el administrador ajusta la pregunta y pide una **respuesta propuesta**: se envía al agente con un `sessionId` nuevo, y el resultado queda como `Faq` en `BORRADOR`, origen `SUGERIDA`. Si el agente falla: aviso, y se puede escribir a mano.
- Los grupos no se guardan: se recalculan en cada pedido.

## Criterios de aceptación

- [ ] Con 2 publicadas, 1 borrador y 1 inactiva, `GET /faqs` devuelve solo las 2 publicadas, por orden; con 7 publicadas posibles, el backoffice rechaza la séptima.
- [ ] `POST /faqs/<id>/ask` sin conversación crea una y guarda el par marcado; con una inactiva → `404 conversation_not_found`; con una pregunta en borrador → `404 faq_not_found`. No llama a n8n.
- [ ] Tras elegir una pregunta, la consulta siguiente llega a n8n con el contexto de la pregunta y la respuesta; la anterior a esa, no.
- [ ] En el chat: la lista en vacío, los chips y "Ver todas" con mensajes, el panel en pantalla completa; sin preguntas o con error al obtenerlas, no hay sección y se puede enviar.
- [ ] La bienvenida aparece siempre y no se guarda; al recuperar la conversación, el par de la pregunta frecuente aparece en su lugar.
- [ ] El backoffice crea, edita, publica y desactiva; sin pregunta o respuesta no guarda y dice qué falta; sin sesión redirige al login.
- [ ] Con el interruptor apagado no se pueden pedir sugerencias, y el estado del sistema lo muestra.
- [ ] Con consultas de prueba (3 conversaciones parecidas, 1 con un correo, 1 desde una pregunta frecuente), se forma un grupo de 3 sin las excluidas; con menos de 3, se informa que no hay grupos.
- [ ] La respuesta propuesta crea un borrador `SUGERIDA` y no aparece en el chat hasta publicarse; con n8n caído, se ve el aviso.

## Diseño

- **Backend:** `core/faq/` (modelo, servicio, agrupado), `web/controllers/faq_controller.py` (backoffice), rutas públicas en `chat_api_controller.py`, contexto para n8n en `chat_service.py`.
- **Marca en el mensaje:** tabla aparte `faq_consulta(mensaje_id, faq_id)`, que `create_all` crea sin tocar las tablas existentes. Alembic queda para después de integrar esta rama (D-017); entonces se podrá pasar a una columna `mensaje.faq_id`.
- **Creación de tablas:** un comando nuevo, sin borrado (`create_all` de las tablas de preguntas frecuentes), que ejecuta Pedro.
- **Agrupado:** coseno sobre embeddings con un umbral configurable y agrupado voraz en `numpy`. El umbral depende del modelo de embeddings: se calibra con datos de prueba.
- **Frontend:** `FaqApiService` + estado en `ChatStore`; componentes de lista, chips, hoja y panel en `app/chat/`; estilos en `theme/assistant.scss`.
- **Descartado:** que el modelo lea todas las consultas y escriba las preguntas (no alcanza con `llama3.2` 3B, y el texto de los estudiantes entraría al prompt del generador); tarea en segundo plano para generar todo junto (no hay cola: la respuesta se pide por grupo, con un tiempo de espera como el del chat).

## Tareas

- [ ] Modelo `Faq` + tabla `faq_consulta`; comando de creación de tablas sin borrar datos.
- [ ] API pública (`GET /faqs`, `POST /faqs/<id>/ask`) + contexto para n8n. Tests `pytest`.
- [ ] Backoffice: CRUD y barra lateral. Tests de rutas (login, validación, límite de 6).
- [ ] Frontend: bienvenida, lista, chips, "Ver todas", panel, elegir pregunta. Tests Vitest; prueba en el navegador (escritorio y móvil).
- [ ] Sugerencias: interruptor (pausa y estado), filtros, agrupado, respuesta propuesta. Tests del filtrado y del agrupado con embeddings falsos.
- [ ] Documentación: `backend-api-chat.md` (endpoints nuevos), `frontend-chat.md`, decisiones, `estado.md`.

## Fuera de alcance

- Generación periódica con temporizador (iteración siguiente: n8n `Schedule Trigger` → endpoint protegido de Flask).
- Que una pregunta cuente como válida por mencionar una materia: no hay catálogo de materias en el sistema.
- Bloquear datos personales en el campo del chat, y una API de estadísticas.
- Arrastrar y soltar para ordenar.
- Alembic y despliegue unificado (D-017).

## Decisiones abiertas

Ninguna. Resueltas el 2026-12-19: registrar la pregunta elegida (D-016.3) y la tabla `faq_consulta` sin Alembic (D-016.6, D-017).

## Cierre

<Pendiente.>
