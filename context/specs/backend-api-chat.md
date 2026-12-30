# API de chat para la interfaz conversacional

- **Estado:** implementada. Falta parte de la prueba con el sistema levantado (ver [Verificación](#verificación)).
- **Creada:** 2026-12-17T17:00-03:00 · **Actualizada:** 2026-12-29T16:30-03:00
- **Relacionado:** US #16 (técnica), #2, #3, #4, #5, #14, #15, #18 · D-003 a D-005, D-008, D-009, D-016, D-019, D-026 · `specs/faq.md` · RF 00, RF 01, RF 06, RF 07

Describe el contrato actual. El historial está en git: `git log --follow -- context/specs/backend-api-chat.md`.

## Objetivo

El frontend envía una consulta y recibe la respuesta del agente, recupera la conversación en curso por su UUID, cancela una consulta en proceso y da de baja una conversación. Toda consulta y su respuesta quedan registradas en `Conversacion` / `Mensaje` para el backoffice.

## Requisitos y reglas

### Generales

- Prefijo `/api/v1/chat`. JSON en ambos sentidos (`Content-Type: application/json`). Público, sin sesión ni cookies (RNF 05).
- Fechas en ISO 8601 en UTC (`…+00:00`); el frontend muestra la hora local (D-008.4).
- Nombres de campos en inglés (D-007). `author` se expone como `user` | `assistant` (se traduce de `USUARIO` | `BOT`).
- Toda respuesta de error tiene la forma:
  ```json
  { "error": { "code": "agent_timeout", "message": "descripción técnica, no se muestra al usuario" } }
  ```
  El frontend elige el texto por `code` (US #16, regla 8).
- `message` es un texto fijo por código; solo los `400` de validación dicen qué campo falló. El detalle técnico (de n8n o de la excepción) va solo al log.
- Si el error ocurre después de guardar el mensaje del usuario (`agent_timeout`, `agent_unavailable`, `request_cancelled` o `internal_error`), el cuerpo incluye además `"conversation_id"` al mismo nivel que `"error"`. Así el frontend conserva la conversación aunque falle la primera consulta.

### 1. Enviar mensaje — `POST /api/v1/chat/messages`

Request:
```json
{
  "message": "¿Cuándo abre la inscripción a cursadas?",
  "conversation_id": "3f1c…-uuid | null",
  "request_id": "9b2e…-uuid",
  "retry": false,
  "faq_id": 7
}
```
- `message` (obligatorio): string. Se recorta (`strip`); debe quedar entre 1 y 1000 caracteres. Se guarda recortado.
- `conversation_id` (opcional): ausente o `null` → conversación nueva. Si viene, debe ser un UUID válido.
- `request_id` (obligatorio): UUID que genera el frontend para cada envío (también para cada reintento). Sirve solo para cancelar; no se persiste.
- `retry` (opcional, por defecto `false`): `true` en los reintentos. Solo evita el duplicado si viene `conversation_id`. Si el último mensaje `USUARIO` de la conversación tiene el mismo texto y no hay un `BOT` con estado `OK` después, no se guarda de nuevo y la respuesta lo devuelve como `user_message` (D-008.2).
- `faq_id` (opcional, D-026): "Preguntar sobre esto". Número entero de una pregunta frecuente que el estudiante eligió antes **en esta conversación**. Exige `conversation_id`. El agente recibe esa pregunta y su respuesta tal como se guardaron en la conversación, solo para esta consulta. El mensaje se guarda igual que cualquier otro, sin marca. Si no es un entero positivo, o la pregunta no se eligió en esta conversación: `400 invalid_request` y no se guarda nada.

Respuesta `200`:
```json
{
  "conversation_id": "3f1c…",
  "user_message": { "id": 41, "author": "user", "content": "…", "created_at": "…", "status": null, "faq_id": null },
  "reply":        { "id": 42, "author": "assistant", "content": "texto en Markdown", "created_at": "…", "status": "ok", "faq_id": null }
}
```
`faq_id` en un mensaje: id de la pregunta frecuente de la que vino el mensaje (sección 6), o `null`. En este endpoint siempre es `null`.

Secuencia en el servidor:
1. Validar el cuerpo (si falla: `400`, no se guarda nada).
2. Con `conversation_id`: buscar la conversación; si no existe, `404 conversation_not_found` (no se guarda nada). Con `faq_id`, buscar en esa conversación la pregunta frecuente y su respuesta guardadas; si no están, `400 invalid_request` (no se guarda nada). Sin `conversation_id`: crear `Conversacion` con `titulo = generar_titulo_conversacion(message)`.
3. Guardar el `Mensaje` `USUARIO`, actualizar `fecha_ultima_interaccion` y **hacer commit antes de llamar a n8n**: el mensaje queda registrado aunque luego haya timeout, error o cancelación (D-005, US #16 escenario 6).
4. Registrar `request_id → conversation_id` como consulta en curso.
5. `POST N8N_WEBHOOK_ASK` con `{"message": <texto>, "sessionId": "<conversation_id>"}`, más `"faq": {"question", "answer"}` si vino `faq_id` (D-026; las sugerencias del backoffice usan el mismo webhook con `"faq_draft": true`, `specs/faq.md`); tiempo de espera `N8N_TIMEOUT_SECONDS` (350 por defecto) de lectura y 5 s de conexión.
6. Si la consulta fue cancelada mientras tanto: no se guarda nada más y se responde `409 request_cancelled` (nadie la lee: el cliente ya abortó).
7. Según el resultado de n8n:
   - `200` con `output` string no vacío → `Mensaje` `BOT`, estado `OK`, contenido = `output`. Respuesta `200`.
   - Tiempo agotado → `504 agent_timeout`.
   - Sin conexión, HTTP ≠ 200, JSON inválido, sin `output` o vacío, o `N8N_WEBHOOK_ASK` sin configurar → `502 agent_unavailable` (se loguea la causa; nunca se devuelve al cliente el detalle de n8n).
   - En ambos errores se guarda además un `Mensaje` `BOT` con estado `TIMEOUT` / `ERROR_API` y como contenido el texto que ve el usuario (tabla de errores) (D-008.1).
8. Actualizar `fecha_ultima_interaccion` con cada mensaje guardado (US #5 regla 1) y quitar `request_id` del registro de consultas en curso.

### 2. Recuperar conversación — `GET /api/v1/chat/conversations/<conversation_id>`

Respuesta `200`:
```json
{
  "conversation_id": "3f1c…",
  "messages": [
    { "id": 41, "author": "user", "content": "…", "created_at": "…", "status": null, "faq_id": 7 },
    { "id": 42, "author": "assistant", "content": "…", "created_at": "…", "status": "ok", "faq_id": 7 }
  ]
}
```
- `faq_id`: los dos mensajes de una pregunta frecuente elegida traen su id (para mostrarlos marcados y ofrecer "Preguntar sobre esto"); el resto, `null`.
- Orden cronológico por `(fecha_hora, id)`: el `id` desempata mensajes con la misma marca de tiempo (`current_timestamp` es la hora de inicio de la transacción).
- `status` de los mensajes `assistant`: `ok` | `timeout` | `agent_error` (de `OK` | `TIMEOUT` | `ERROR_API`; `SIN_INFO` → `no_info`, no se usa en el MVP).
- UUID mal formado → `400 invalid_request`. Inexistente → `404 conversation_not_found`; el frontend olvida el ID y muestra la conversación vacía (D-005).
- Una conversación con `activa = false` se trata como inexistente: `404 conversation_not_found` (D-009). Lo mismo en `POST /messages`.
- No devuelve título, favorita ni otros datos del backoffice.

### 3. Cancelar — `POST /api/v1/chat/requests/<request_id>/cancel`

- Sin cuerpo. Respuesta `200`: `{ "conversation_id": "3f1c… | null" }`.
  - Devuelve el `conversation_id` si la consulta está en curso: así el frontend lo conserva aunque fuera la primera consulta y todavía no lo conociera.
  - `null` si la consulta ya terminó o todavía no llegó al servidor.
- Siempre marca el `request_id` como cancelado (hasta que termine la consulta o, si todavía no llegó, por 5 min), así que es idempotente y cubre la carrera "el cancel llega antes que el envío".
- UUID mal formado → `400 invalid_request`.
- Uso esperado del frontend: aborta su petición HTTP y llama a este endpoint. El mensaje del usuario queda guardado y la respuesta se descarta (D-005, US #14).
- Si la respuesta ya se había guardado antes de cancelar, queda guardada (carrera rara; se acepta).

### 4. Cerrar conversación — `POST /api/v1/chat/conversations/<conversation_id>/close` (D-009)

- Sin cuerpo. Baja lógica: pone `activa = false`; no borra mensajes. El backoffice la sigue mostrando como "Inactiva".
- Respuesta `200`: `{ "conversation_id": "3f1c…" }`. Idempotente (cerrar dos veces responde `200`).
- UUID mal formado → `400 invalid_request`. Inexistente → `404 conversation_not_found`.
- Uso esperado: el frontend lo llama al confirmar "Nueva conversación", después de olvidar el ID; si falla, no reintenta.

### 5. Preguntas frecuentes — `GET /api/v1/chat/faqs` (D-016)

- Respuesta `200`: `{ "faqs": [ { "id": 7, "question": "…", "answer": "texto en Markdown" } ] }`.
- Solo las activas y no eliminadas, por `orden` (su posición en el panel del backoffice, D-027) y luego por `id`, como mucho 6. Sin ninguna: `{ "faqs": [] }`.
- El frontend ya tiene la respuesta, pero no la muestra sin pasar por la sección 6: así queda registrada.

### 6. Elegir una pregunta frecuente — `POST /api/v1/chat/faqs/<faq_id>/ask` (D-016.3)

- Cuerpo (opcional): `{ "conversation_id": "3f1c…-uuid | null" }`. Si viene, tiene que ser un objeto JSON válido. Sin `conversation_id`, crea la conversación, con la pregunta como título.
- Guarda dos mensajes, la pregunta (`USUARIO`) y la respuesta guardada (`BOT`, estado `OK`), y los marca en `faq_consultas`. **No llama a n8n.**
- Respuesta `200`: la misma forma que la sección 1, con `faq_id` en los dos mensajes.
- Errores: `faq_id` que no es un entero positivo, o `conversation_id` mal formado → `400 invalid_request`. Pregunta inexistente, inactiva o eliminada en el backoffice (D-027) → `404 faq_not_found`. Conversación inexistente o dada de baja → `404 conversation_not_found`. En todos, no se guarda nada.

### Errores y textos

| `code` | HTTP | Cuándo | Texto que muestra el frontend | Reintentar |
|---|---|---|---|---|
| `invalid_request` | 400 | JSON inválido, falta `message` o `request_id`, tipos o UUID mal formados, `faq_id` que no se eligió en la conversación; también rutas inexistentes (404), métodos no permitidos (405) y cuerpos de más de 16 KiB (413) de la API | "No pudimos procesar tu consulta en este momento." | No |
| `invalid_message` | 400 | `message` vacío tras recortar o de más de 1000 caracteres | Igual que el anterior (el frontend ya lo impide, D-004) | No |
| `faq_not_found` | 404 | La pregunta frecuente elegida ya no está activa o se eliminó | "Esa pregunta frecuente ya no está disponible. Elige otra o escribe tu consulta."; vuelve a pedir el listado (sección 5) | No |
| `conversation_not_found` | 404 | `conversation_id` inexistente | Ninguno: olvida el ID; en `GET` muestra la conversación vacía; en `POST` reenvía la consulta sin `conversation_id`, sin mostrar error (D-008.3) | — |
| `request_cancelled` | 409 | La consulta se canceló mientras esperaba a n8n | Ninguno (el frontend ya muestra "abortada") | — |
| `agent_timeout` | 504 | n8n no respondió en `N8N_TIMEOUT_SECONDS` | "No pudimos procesar tu consulta en este momento." (US #3 esc. 2) | Sí |
| `agent_unavailable` | 502 | n8n caído, con error o con respuesta inválida | "Servicio de la Facultad fuera de servicio. No pudimos procesar tu consulta en este momento: haz otra consulta o inténtalo más tarde." (US #3 esc. 4) | Sí |
| `internal_error` | 500 | Excepción no controlada (p. ej. base caída) | Igual que `agent_unavailable` | Sí |
| — (sin respuesta) | — | Sin conexión, CORS o 6 minutos del frontend agotados | "No pudimos conectarnos con el asistente. Revisa tu conexión e inténtalo de nuevo." (US #3 esc. 5) | Sí |

Los errores `500` y `405` de la API se devuelven con este formato JSON, no con la página HTML de Flask.

### Tiempos de espera (D-005, D-019)

- Flask → n8n: `N8N_TIMEOUT_SECONDS`, por defecto `350` (lectura); conexión 5 s.
- Frontend → Flask: `360 000 ms` en `src/environments/` (`chatRequestTimeoutMs`). Si vence, el frontend aborta y además llama a cancelar.

### CORS (US #16 regla 7)

- Solo en `/api/v1/chat/*`. `Access-Control-Allow-Origin` refleja el `Origin` solo si está en `CORS_ALLOWED_ORIGINS` (lista separada por comas; por defecto `http://localhost:4200`). Nunca `*`.
- Preflight `OPTIONS`: `204`, `Access-Control-Allow-Methods: GET, POST, OPTIONS`, `Access-Control-Allow-Headers: Content-Type`, `Access-Control-Max-Age: 600`, `Vary: Origin`. Sin `Allow-Credentials`.
- El backoffice no cambia.

### Configuración (variables de entorno, RNF 03)

| Variable | Por defecto | Uso |
|---|---|---|
| `N8N_WEBHOOK_ASK` | — | URL del webhook del agente |
| `N8N_TIMEOUT_SECONDS` | `350` | Espera máxima a n8n |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:4200` | Orígenes del frontend |

Se definen en `docker-compose.yml` (servicio `flask`).

## Diseño

- **`src/web/controllers/chat_api_controller.py`**: blueprint `chat_api`, sin `login_required`. Validación, errores en JSON y CORS.
- **`src/core/conversation/chat_service.py`**: lógica sin Flask (crear o buscar la conversación, guardar, llamar al agente, serializar). Las excepciones están en `errors.py` y el controlador las traduce a HTTP.
- **`src/core/agent_client.py`**: `ask_agent(message, session_id)` con `httpx`. En los tests se reemplaza por un doble, sin red.
- **Cancelaciones en memoria:** la de una consulta en curso vale hasta que termina, por más que n8n tarde; la que llega antes que su envío vence a los 5 minutos (hasta 10 000). Alcanza porque Flask corre en un único proceso (`python app.py`). Con varios procesos (gunicorn) hay que moverlas a la base u otro almacenamiento.
- **Fechas:** se fijan desde Python en UTC, no con `server_default`, porque el PostgreSQL de los tests toma la zona del sistema (D-008.4).
- **Estados:** `EstadoRespuesta` (`OK`, `TIMEOUT`, `SIN_INFO`, `ERROR_API`) se busca por `nombre`, no por id.
- **Descartado:** `flask-cors` (el manejo manual son ~15 líneas); detectar que el cliente cortó la conexión (el servidor de Flask no lo expone de forma confiable); crear la conversación con un `POST` previo (la US #4 regla 5 pide crearla con la primera consulta); respuesta en streaming (n8n responde todo al final).

**Limitación conocida:** la memoria de n8n guarda también la respuesta de una consulta cancelada o que Flask dio por vencida. Se resuelve si Flask le envía el historial (D-005, después del MVP).

## Verificación

- `poetry run pytest` desde `backend-flask/`: `tests/test_chat_api.py` cubre las reglas de esta spec y `tests/test_agent_client.py`, el cliente contra un servidor HTTP local, y `tests/test_faq_api.py`, las secciones 5 y 6 y `faq_id`.
- Con el sistema levantado se probaron, desde el frontend, el envío, la segunda consulta, cancelar, recuperar, cerrar y n8n caído (2026-12-17).
- **Sin probar** con el sistema levantado: validaciones, CORS y tiempo agotado, con `curl`.

## Fuera de alcance

- Caso "sin información" (`SIN_INFO`) y caída de la API de Gestión Docente detectada por el agente (D-003).
- Límite de tasa por IP o protección contra abuso de la API pública.
