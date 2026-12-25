# API de chat para la interfaz conversacional

- **Estado:** implementada; falta la integración manual con `docker compose up`
- **Creada:** 2026-12-17T17:00-03:00 · **Actualizada:** 2026-12-17T21:40-03:00
- **Relacionado:** US #16 (técnica), #2, #3, #4, #5, #14, #15 · D-003, D-004, D-005, D-007, D-008, D-009 · RF 00, RF 01, RF 06, RF 07

## Objetivo

El frontend puede enviar una consulta y recibir la respuesta del agente, recuperar la conversación en curso por su UUID y cancelar una consulta en proceso, contra `backend-flask` y sin el mock. Toda consulta y su respuesta quedan registradas en `Conversacion` / `Mensaje` para el backoffice.

## Contexto

- **No hay API de chat.** El único cliente de n8n que existió fue `src/core/whatsapp_service.py` (eliminado en `3b4b38c`): `POST N8N_WEBHOOK_ASK` con `{"message", "sessionId"}`, leía `output` de la respuesta y usaba `requests` con 60 s.
- **Modelos** (`src/core/conversation/`, se usan tal cual, sin cambio de esquema):
  - `Conversacion`: `id` UUID (default `uuid4`), `titulo` String(50) no nulo, `fecha_creacion`, `fecha_ultima_interaccion`, `es_favorita`, `activa`. `mensajes` ordenados por `Mensaje.fecha_hora`.
  - `Mensaje`: `id` BigInteger identity, `autor` ∈ {`USUARIO`, `BOT`}, `contenido` Text no nulo, `estado_respuesta_id` nulo para `USUARIO` y obligatorio para `BOT` (check constraint), `fecha_hora` con `server_default=current_timestamp`.
  - `EstadoRespuesta`: filas sembradas por `reset-db`: `OK`, `TIMEOUT`, `SIN_INFO`, `ERROR_API` (se buscan por `nombre`, no por id).
  - `generar_titulo_conversacion(mensaje)` (`conversation/__init__.py`): primeros 50 caracteres normalizados.
- **Configuración** (`src/core/config.py`): no hay nada de n8n, tiempos ni CORS. `N8N_WEBHOOK_ASK` ya llega al contenedor por `docker-compose.yml`.
- **Servidor:** `python app.py` (servidor de desarrollo de Flask, un proceso, con hilos). Lo usa también la imagen de Docker.
- **Dependencias:** `httpx` está declarada en `pyproject.toml`; `requests` solo llega como transitiva. No hay `flask-cors`.
- **n8n** (`n8n/workflows/chatbot_unlp v9.1.json`), nodo `Webhook`: `POST /webhook/chatbot-unlp`, `responseMode: lastNode`. Cadena `Webhook → AI Agent1 → Edit Fields`. El agente lee `body.message`; la memoria (`Simple Memory`) usa `body.sessionId` con `contextWindowLength: 0`. La respuesta es `{"output": "<texto>"}`.
- **Mock** (`backend-falso/app.py`): `POST /api/v1/chat` `{message}` → `{response}`, CORS `*`. El contrato nuevo lo reemplaza; el mock no se adapta (se elimina cuando la API real sea estable, D-007).
- **Frontend actual:** URLs fijas a `http://localhost:5000/api/v1/...` en `chat.page.ts`; `environment.ts` no tiene `apiUrl`.

## Requisitos y reglas

### Generales

- Prefijo `/api/v1/chat`. JSON en ambos sentidos (`Content-Type: application/json`). Público, sin sesión ni cookies (RNF 05).
- Fechas en ISO 8601 en UTC (`…+00:00`); el frontend muestra la hora local (decisión 4).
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
  "retry": false
}
```
- `message` (obligatorio): string. Se recorta (`strip`); debe quedar entre 1 y 1000 caracteres. Se guarda recortado.
- `conversation_id` (opcional): ausente o `null` → conversación nueva. Si viene, debe ser un UUID válido.
- `request_id` (obligatorio): UUID que genera el frontend para cada envío (también para cada reintento). Sirve solo para cancelar; no se persiste.
- `retry` (opcional, por defecto `false`): `true` en los reintentos. Si el último mensaje `USUARIO` de la conversación tiene el mismo texto y no hay un `BOT` con estado `OK` después, no se guarda de nuevo y la respuesta lo devuelve como `user_message` (decisión 2).

Respuesta `200`:
```json
{
  "conversation_id": "3f1c…",
  "user_message": { "id": 41, "author": "user", "content": "…", "created_at": "…", "status": null },
  "reply":        { "id": 42, "author": "assistant", "content": "texto en Markdown", "created_at": "…", "status": "ok" }
}
```

Secuencia en el servidor:
1. Validar el cuerpo (si falla: `400`, no se guarda nada).
2. Con `conversation_id`: buscar la conversación; si no existe, `404 conversation_not_found` (no se guarda nada). Sin `conversation_id`: crear `Conversacion` con `titulo = generar_titulo_conversacion(message)`.
3. Guardar el `Mensaje` `USUARIO`, actualizar `fecha_ultima_interaccion` y **hacer commit antes de llamar a n8n**: el mensaje queda registrado aunque luego haya timeout, error o cancelación (D-005, US #16 escenario 6).
4. Registrar `request_id → conversation_id` como consulta en curso.
5. `POST N8N_WEBHOOK_ASK` con `{"message": <texto>, "sessionId": "<conversation_id>"}`; tiempo de espera `N8N_TIMEOUT_SECONDS` (350 por defecto) de lectura y 5 s de conexión.
6. Si la consulta fue cancelada mientras tanto: no se guarda nada más y se responde `409 request_cancelled` (nadie la lee: el cliente ya abortó).
7. Según el resultado de n8n:
   - `200` con `output` string no vacío → `Mensaje` `BOT`, estado `OK`, contenido = `output`. Respuesta `200`.
   - Tiempo agotado → `504 agent_timeout`.
   - Sin conexión, HTTP ≠ 200, JSON inválido, sin `output` o vacío, o `N8N_WEBHOOK_ASK` sin configurar → `502 agent_unavailable` (se loguea la causa; nunca se devuelve al cliente el detalle de n8n).
   - En ambos errores se guarda además un `Mensaje` `BOT` con estado `TIMEOUT` / `ERROR_API` y como contenido el texto que ve el usuario (tabla de errores) (decisión 1).
8. Actualizar `fecha_ultima_interaccion` con cada mensaje guardado (US #5 regla 1) y quitar `request_id` del registro de consultas en curso.

### 2. Recuperar conversación — `GET /api/v1/chat/conversations/<conversation_id>`

Respuesta `200`:
```json
{
  "conversation_id": "3f1c…",
  "messages": [
    { "id": 41, "author": "user", "content": "…", "created_at": "…", "status": null },
    { "id": 42, "author": "assistant", "content": "…", "created_at": "…", "status": "ok" }
  ]
}
```
- Orden cronológico por `(fecha_hora, id)`: el `id` desempata mensajes con la misma marca de tiempo (`current_timestamp` es la hora de inicio de la transacción).
- `status` de los mensajes `assistant`: `ok` | `timeout` | `agent_error` (de `OK` | `TIMEOUT` | `ERROR_API`; `SIN_INFO` → `no_info`, no se usa en el MVP).
- UUID mal formado → `400 invalid_request`. Inexistente → `404 conversation_not_found`; el frontend olvida el ID y muestra la conversación vacía (D-005).
- Una conversación con `activa = false` se trata como inexistente: `404 conversation_not_found` (D-009). Lo mismo en `POST /messages`.
- No devuelve título, favorita ni otros datos del backoffice.

### 3. Cancelar — `POST /api/v1/chat/requests/<request_id>/cancel`

- Sin cuerpo. Respuesta `200`: `{ "conversation_id": "3f1c… | null" }`.
  - Devuelve el `conversation_id` si la consulta está en curso: así el frontend lo conserva aunque fuera la primera consulta y todavía no lo conociera.
  - `null` si la consulta ya terminó o todavía no llegó al servidor.
- Siempre marca el `request_id` como cancelado (vence a los 5 min), así que es idempotente y cubre la carrera "el cancel llega antes que el envío".
- UUID mal formado → `400 invalid_request`.
- Uso esperado del frontend: aborta su petición HTTP y llama a este endpoint. El mensaje del usuario queda guardado y la respuesta se descarta (D-005, US #14).
- Si la respuesta ya se había guardado antes de cancelar, queda guardada (carrera rara; se acepta).

### 4. Cerrar conversación — `POST /api/v1/chat/conversations/<conversation_id>/close` (D-009)

- Sin cuerpo. Baja lógica: pone `activa = false`; no borra mensajes. El backoffice la sigue mostrando como "Inactiva".
- Respuesta `200`: `{ "conversation_id": "3f1c…" }`. Idempotente (cerrar dos veces responde `200`).
- UUID mal formado → `400 invalid_request`. Inexistente → `404 conversation_not_found`.
- Uso esperado: el frontend lo llama al confirmar "Nueva conversación", después de olvidar el ID; si falla, no reintenta.

### Errores y textos

| `code` | HTTP | Cuándo | Texto que muestra el frontend | Reintentar |
|---|---|---|---|---|
| `invalid_request` | 400 | JSON inválido, falta `message` o `request_id`, tipos o UUID mal formados; también rutas inexistentes (404), métodos no permitidos (405) y cuerpos de más de 16 KiB (413) de la API | "No pudimos procesar tu consulta en este momento." | No |
| `invalid_message` | 400 | `message` vacío tras recortar o de más de 1000 caracteres | Igual que el anterior (el frontend ya lo impide, D-004) | No |
| `conversation_not_found` | 404 | `conversation_id` inexistente | Ninguno: olvida el ID; en `GET` muestra la conversación vacía; en `POST` reenvía la consulta sin `conversation_id`, sin mostrar error (decisión 3) | — |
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

### Configuración nueva (variables de entorno, RNF 03)

| Variable | Por defecto | Uso |
|---|---|---|
| `N8N_WEBHOOK_ASK` | — (existe) | URL del webhook del agente |
| `N8N_TIMEOUT_SECONDS` | `350` | Espera máxima a n8n |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:4200` | Orígenes del frontend |

Se agregan a `docker-compose.yml` (servicio `flask`) y a la plantilla `.env.example` de la raíz (la edita el usuario si el agente no tiene acceso).

## Criterios de aceptación

- [ ] **Dado** un `message` válido sin `conversation_id`, **cuando** se hace `POST /messages` y n8n responde `{"output": "…"}`, **entonces** `200` con `conversation_id` nuevo, y en la base hay una `Conversacion` con título = primeros 50 caracteres y dos `Mensaje` (`USUARIO`; `BOT` con estado `OK`).
- [ ] **Dado** una conversación existente, **cuando** se envía otro mensaje con su ID, **entonces** se agregan dos mensajes a esa conversación y `fecha_ultima_interaccion` avanza.
- [ ] n8n recibe exactamente `{"message": <texto recortado>, "sessionId": "<conversation_id>"}`.
- [ ] `message` vacío, solo espacios, de 1001 caracteres o no string → `400 invalid_message`/`invalid_request` y no se crea nada. Con 1000 caracteres → `200`.
- [ ] `conversation_id` mal formado → `400 invalid_request`; inexistente → `404 conversation_not_found`; en ambos no se guarda nada.
- [ ] Falta `request_id` o no es UUID → `400 invalid_request`.
- [ ] n8n supera el tiempo → `504 agent_timeout`; n8n caído, HTTP 500, JSON sin `output` o `N8N_WEBHOOK_ASK` vacío → `502 agent_unavailable`. En todos queda guardado el mensaje del usuario y un `BOT` con estado `TIMEOUT` / `ERROR_API`.
- [ ] **Dado** una conversación cuyo último mensaje es un `USUARIO` seguido de un `BOT` de error, **cuando** se reenvía el mismo texto con `retry: true`, **entonces** no se crea otro `USUARIO` y se agrega el `BOT` `OK`. Con `retry: false`, o con otro texto, sí se crea.
- [ ] **Dado** una consulta en curso, **cuando** se llama a cancelar con su `request_id`, **entonces** responde `200` con su `conversation_id`, el envío termina en `409 request_cancelled` y en la base queda solo el mensaje del usuario.
- [ ] Cancelar un `request_id` desconocido → `200 {"conversation_id": null}`; si después llega un envío con ese `request_id`, la respuesta del agente no se guarda.
- [ ] `GET /conversations/<id>` devuelve los mensajes en orden `(fecha_hora, id)` con `author`, `content`, `created_at` (en UTC, `+00:00`) y `status`; los `BOT` de error vienen con `status` `timeout` / `agent_error`.
- [x] `POST /conversations/<id>/close` → `200` e idempotente, `activa = false` sin borrar mensajes; inexistente → `404`; mal formado → `400`. Después, `GET` y `POST /messages` con ese ID → `404 conversation_not_found` (D-009).
- [ ] Preflight y respuestas desde `http://localhost:4200` llevan `Access-Control-Allow-Origin: http://localhost:4200`; desde otro origen, no llevan la cabecera. Las rutas del backoffice no tienen cabeceras CORS.
- [ ] Los errores de `/api/v1/chat/*` (incluidos `404`, `405` y `500`) son JSON con `error.code`.
- [ ] `poetry run pytest` pasa; integración manual con `curl` contra `docker compose up` (envío, recuperación, n8n detenido).

## Diseño

- **`src/web/controllers/chat_api_controller.py`** — blueprint `chat_api`, `url_prefix="/api/v1/chat"`: validación, mapeo de errores a JSON (`errorhandler` del blueprint) y CORS (`after_request` + rutas `OPTIONS`). Se registra en `create_app()`. Sin `login_required`.
- **`src/core/conversation/chat_service.py`** — lógica sin Flask: crear o buscar la conversación, guardar mensajes, llamar al agente, serializar. Excepciones propias (`ConversationNotFound`, `AgentTimeout`, `AgentUnavailable`, `RequestCancelled`) que el controlador traduce a HTTP.
- **`src/core/agent_client.py`** — `ask_agent(message, session_id) -> str` con `httpx` (ya declarada) y la configuración de `current_app.config`. Se reemplaza en los tests con un doble (monkeypatch), sin red.
- **Registro de cancelaciones** — en memoria (`dict` + `threading.Lock`, entradas con vencimiento de 5 min) dentro de `chat_service.py`. Alcanza porque Flask corre en un único proceso (`python app.py`). Si se pasa a varios procesos (gunicorn), hay que moverlo a la base o a otro almacenamiento.
- **Configuración** — `Config` lee `N8N_WEBHOOK_ASK`, `N8N_TIMEOUT_SECONDS` y `CORS_ALLOWED_ORIGINS`; `TestingConfig` usa valores fijos.
- **Fechas** — el servicio fija `fecha_hora` y `fecha_ultima_interaccion` desde Python en UTC (`datetime.now(timezone.utc)` sin `tzinfo`, porque las columnas no tienen zona) y las serializa con `+00:00`. No se usa `server_default`: el contenedor `postgres` está en UTC (sin `TZ` en `docker-compose.yml`), pero el PostgreSQL efímero de los tests toma la zona del sistema. Además evita marcas de tiempo iguales dentro de una transacción.
- **Sin cambio de esquema** ni `reset-db`.
- **Descartadas:**
  - `flask-cors`: suma una dependencia para un origen y dos métodos; el manejo manual son ~15 líneas.
  - Detectar que el cliente cortó la conexión en lugar de un endpoint de cancelar: el servidor de desarrollo de Flask no lo expone de forma confiable.
  - Crear la conversación con un `POST /conversations` previo: la US #4 (regla 5) pide crearla con la primera consulta; el `request_id` resuelve la cancelación de esa primera consulta.
  - Guardar `request_id` en la base: requiere cambiar el esquema y `reset-db`.
  - Respuesta en streaming: n8n responde con `lastNode` (todo al final).

### n8n (workflow v9.1)

- Contrato de entrada y salida ya compatible: no cambia.
- `Simple Memory.contextWindowLength`: de `0` a `10` (D-005). Es un cambio en el workflow, que lo importa el usuario en n8n.
- **Limitación conocida:** la memoria de n8n guarda también la respuesta de una consulta cancelada o que el backend dio por vencida, aunque Flask no la guarde. Se resuelve con la opción recomendada en D-005 (Flask envía el historial a n8n), fuera del MVP.

## Tareas

- [x] Config: variables nuevas en `config.py`, `docker-compose.yml` y plantilla `.env.example` (esta última, por el usuario si hace falta).
- [x] `agent_client.ask_agent` con `httpx` y mapeo de excepciones.
- [x] `chat_service`: enviar, recuperar, registro de cancelaciones.
- [x] `chat_api_controller`: rutas, validación, errores JSON, CORS; registro en `create_app()`.
- [x] Tests (`tests/test_chat_api.py` y `tests/test_agent_client.py`, con el `conftest.py` existente y el agente simulado): un caso por criterio de aceptación; cancelación simulando que el cancel llega durante `ask_agent`.
- [x] Workflow v9.1: `contextWindowLength: 10`.
- [ ] Integración manual con `curl` (`docker compose up`): envío, conversación existente, recuperar, n8n detenido.
- [x] Documentación: `context/estado.md`, cierre de esta spec y `AGENTS.md` (mapa del backend).

## Fuera de alcance

- Preguntas frecuentes, caso "sin información" (`SIN_INFO`) y caída de la API de Gestión Docente detectada por el agente (D-003).
- Límite de tasa por IP o protección contra abuso de la API pública.
- Bug de `conversation_controller.view` con UUID inexistente (US #11): es del backoffice.
- Mover a Flask el contexto de la conversación (D-005, después del MVP).
- Eliminar `backend-falso/` (cuando la API sea estable, D-007): hecho el 2026-12-18.

## Decisiones abiertas

Ninguna. Las cuatro propuestas se acordaron con Pedro el 2026-12-17 (D-008):

1. **Fallo del agente:** se guarda un `Mensaje` `BOT` con estado `TIMEOUT` o `ERROR_API` y el texto que vio el usuario. `GET` lo devuelve con `status` y el frontend lo muestra como error, sin Reintentar.
2. **Reintentar:** con `retry: true` no se vuelve a guardar el mismo mensaje del usuario si sigue sin respuesta `OK`. El `BOT` de error anterior queda.
3. **`POST` con `conversation_id` inexistente:** `404 conversation_not_found`; el frontend olvida el ID y reenvía la consulta como primera de una conversación nueva, sin mostrar error.
4. **Fechas:** se guardan y se devuelven en UTC (`+00:00`); el frontend muestra la hora local.

## Cierre

**Verificado (2026-12-17):**
- `poetry run pytest` en `backend-flask/`: 53 tests pasan (4 previos, 40 de `test_chat_api.py` y 9 de `test_agent_client.py`), con PostgreSQL efímero. Hay un test por criterio de aceptación; el cliente de n8n se prueba contra un servidor HTTP local (respuesta correcta, tiempo agotado, HTTP 500, no JSON, sin `output`, conexión rechazada, URL vacía o mal formada).
- Prueba de humo con el servidor real de Flask (con hilos), un PostgreSQL efímero y un n8n falso lento: envío con CORS, preflight `204`, cancelación por HTTP de una consulta en curso (`409` en el envío y el `conversation_id` en el cancel), historial y `404` en JSON.
- Revisión con contexto limpio (subagente `reviewer`); se corrigieron sus hallazgos: transacción abierta durante la espera a n8n, detalle técnico expuesto en `message`, carrera del cancel en la primera consulta, `HTTPException` dentro de la API convertido en `500`, sin límite de tamaño del cuerpo, `404`/`405` sin CORS, registro de cancelaciones sin tope, `InvalidURL` sin mapear y `500` sin `conversation_id`.

**No verificado:** la integración con `docker compose up` y el n8n real (el sandbox del agente no accede a Docker), ni el workflow v9.1 reimportado en n8n.

**Desvíos respecto de lo planeado:**
- Los errores posteriores a guardar el mensaje del usuario devuelven también `conversation_id` (si falla la primera consulta, el frontend lo necesita para seguir en la misma conversación y para reintentar).
- Las excepciones están en `src/core/conversation/errors.py` (las usan el cliente del agente y el servicio).
- El UUID de una conversación nueva se genera en Python (antes del commit), para registrar la consulta en curso antes de guardar y no releer la fila mientras se espera a n8n.
- Agregados no previstos: límite de 16 KiB del cuerpo (`413`) y tope de 10 000 cancelaciones en memoria.
- `.env.example` no se tocó desde el agente (no tiene acceso): hay que agregar ahí `N8N_TIMEOUT_SECONDS` y `CORS_ALLOWED_ORIGINS`.

**Agregado (2026-12-17T21:40-03:00, D-009):** endpoint de cierre (baja lógica) y `404` para conversaciones inactivas; 4 tests nuevos (`pytest`: 57 pasan).

**Pendiente:** integración con `docker compose up`; frontend contra esta API; eliminar `backend-falso/` cuando sea estable (D-007).
