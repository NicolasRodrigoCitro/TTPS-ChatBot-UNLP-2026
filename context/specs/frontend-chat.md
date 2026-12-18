# Interfaz de chat contra la API real

- **Estado:** incremento 1 terminado (probado por Pedro en el navegador). Incrementos 2 a 4 pendientes
- **Creada:** 2026-12-17T21:00-03:00 · **Actualizada:** 2026-12-17T23:30-03:00
- **Relacionado:** US #2, #3, #4, #6, #8, #14, #15 (incremento 1) · US #10 (incrementos 2 a 4) · D-003, D-004, D-005, D-008, D-009 · `specs/backend-api-chat.md` (contrato)

## Objetivo

El estudiante usa el chat contra `backend-flask` (sin el mock): envía consultas, ve el procesamiento, cancela, recibe errores específicos con Reintentar, ve las respuestas en Markdown, recupera su conversación al volver (ID en `localStorage`, 24 h) e inicia una nueva con confirmación.

## Contexto

- **Frontend actual** (`frontend/src/app/chat/`): punto de partida descartable. Usa el mock (`POST /api/v1/chat` → `{response}`, `/api/v1/list-faqs`, `/api/v1/ask-faq`, que la API real no tiene), URLs fijas en `chat.page.ts`, timeout de 3 s, textos de error viejos, sin `localStorage`, sin cancelar ni Markdown, y estado repartido entre componentes con `markForCheck()` manual. `environment.ts` solo tiene `production`.
- **Angular 22 sin `zone.js`** (no está en `package.json` ni en `polyfills`): la detección de cambios es *zoneless*, así que el estado tiene que ser `signal`s.
- **API real** (verificado en `chat_api_controller.py`, `chat_service.py`, `errors.py`):
  - `POST /messages` `{message, conversation_id|null, request_id, retry}` → `200 {conversation_id, user_message, reply}`; mensajes `{id, author: user|assistant, content, created_at (UTC +00:00), status: null|ok|timeout|agent_error|no_info}`.
  - `GET /conversations/<id>` → `200 {conversation_id, messages[]}`; `404 conversation_not_found`.
  - `POST /requests/<request_id>/cancel` (sin cuerpo) → `200 {conversation_id|null}`.
  - `POST /conversations/<id>/close` (sin cuerpo) → `200 {conversation_id}`; baja lógica, idempotente (D-009). Una conversación cerrada responde `404` en `GET` y `POST`.
  - Errores: `{error: {code, message}}` y, si el mensaje del usuario ya se guardó (`agent_timeout`, `agent_unavailable`, `request_cancelled`, `internal_error`), `conversation_id` al mismo nivel.
  - `retry: true` solo deduplica si viene `conversation_id` (el servidor no busca el mensaje en una conversación nueva).

## Requisitos y reglas

### Configuración (`src/environments/`)

- `environment.ts` y `environment.prod.ts`: `chatApiUrl: 'http://localhost:5000/api/v1/chat'` y `chatRequestTimeoutMs: 100_000`. En prod el mismo valor, porque la demo es local (D-003).
- Ninguna URL fuera de `environments/` (RNF 03).

### Envío (US #2)

- Botón Enviar deshabilitado si el texto recortado está vacío o supera 1000 caracteres. Con más de 1000 se muestra "Máximo 1000 caracteres" y el contador `n/1000`; el texto no se trunca.
- Se envía el texto recortado. Enter envía; Shift+Enter hace salto de línea.
- Cada envío (y cada reintento) lleva un `request_id` nuevo (`crypto.randomUUID()`).
- Al enviar: aparece la burbuja del usuario con la hora local, el indicador "Procesando tu consulta", el campo queda bloqueado y Enviar se reemplaza por Cancelar (D-004.5). Bloqueado, el campo se ve gris oscuro con el texto "Espera la respuesta para volver a escribir…" (pedido de Pedro, 2026-12-17).
- Respuesta `200`: se guarda `conversation_id` (US #2 esc. 3, US #8) y se agrega la respuesta del asistente.

### Errores y Reintentar (US #3, D-004.7, D-008)

| Causa | Texto | Reintentar |
|---|---|---|
| `agent_timeout` | "No pudimos procesar tu consulta en este momento." | Sí |
| `agent_unavailable`, `internal_error`, otro `5xx` | "Servicio de la Facultad fuera de servicio. No pudimos procesar tu consulta en este momento: haz otra consulta o inténtalo más tarde." | Sí |
| Sin respuesta (status 0, CORS) o 100 s agotados | "No pudimos conectarnos con el asistente. Revisa tu conexión e inténtalo de nuevo." | Sí |
| `invalid_request`, `invalid_message`, otro `4xx` | "No pudimos procesar tu consulta en este momento." | No |
| `request_cancelled` (409) | Ninguno (ya se mostró "Cancelaste la consulta.") | — |
| `conversation_not_found` en `POST` | Ninguno: se olvida el ID y se reenvía una vez sin `conversation_id` ni `retry` (D-008.3) | — |

- Si el error trae `conversation_id`, se guarda (aunque fuera la primera consulta).
- El error se muestra como burbuja de error del asistente. **Reintentar** quita esa burbuja, muestra de nuevo el indicador y reenvía el mismo texto con `retry: true` y el `conversation_id` conocido. El mensaje del usuario no se duplica en pantalla (US #3 esc. 6).
- Solo la última burbuja de error tiene Reintentar, y solo si no hay otra consulta después.
- **Quitar advertencias** (pedido de Pedro, 2026-12-17): una burbuja de error que no ofrece Reintentar (la conversación siguió, o no es recuperable) tiene una cruz en la esquina que la quita de la pantalla. Es solo visual: no cambia lo guardado en el servidor.
- Al recuperar la conversación, una falla guardada seguida de una respuesta del asistente (un Reintentar que funcionó) no se muestra, igual que en la sesión en vivo. Las demás fallas se muestran con la cruz; al recargar vuelven a aparecer.
- A los 100 s el frontend aborta y además llama a cancelar (spec de la API): si devuelve `conversation_id`, se guarda.

### Cancelar (US #14, D-004.6)

- Cancelar aborta la petición HTTP (`unsubscribe`), quita el indicador, muestra el aviso centrado "Cancelaste la consulta.", desbloquea el campo y llama a `POST /requests/<request_id>/cancel`. Si responde `conversation_id` y no había uno, se guarda. Si la llamada falla, se ignora.
- Sin Reintentar después de cancelar. La siguiente consulta sigue en la misma conversación.

### Persistencia y recuperación (US #8, #15, D-005)

- `localStorage`, clave `chat.conversation`, valor `{"id": "<uuid>", "lastActivity": <epoch ms>}`. `lastActivity` se actualiza cada vez que se envía una consulta en esa conversación.
- Al abrir el chat: sin clave, con JSON inválido o con `lastActivity` de hace más de 24 h → se borra la clave y se muestra la conversación vacía (US #8 esc. 3).
- Con un ID vigente → `GET /conversations/<id>` con indicador de carga:
  - `200`: se muestran los mensajes en orden; los `assistant` con `status` `timeout`/`agent_error` como burbuja de error **sin** Reintentar (D-008.1).
  - `404`: se olvida el ID y se muestra la conversación vacía, sin error (US #15 esc. 2).
  - Otro error o sin conexión: se conserva el ID y se muestra el error de conexión (tabla anterior) con Reintentar, que repite la recuperación (US #15 esc. 3). Mientras tanto no se puede enviar.
- Una consulta cancelada no se guarda con respuesta en el servidor: al recuperar, se ve el mensaje del usuario sin respuesta ni aviso (aceptado).

### Conversación vacía y "Nueva conversación" (US #4)

- Vacía: "¿En qué puedo ayudarte?" y "Consulta sobre cursadas, finales, cartelera y trámites de la Facultad de Informática." No se guarda como mensaje.
- "Nueva conversación" abre la confirmación con el título, el texto y los botones de la US #4 esc. 3. Confirmar borra la clave de `localStorage`, vacía la pantalla y, si había ID, llama a `POST /conversations/<id>/close` sin esperar ni reintentar (D-009); Cancelar no cambia nada.
- El botón está deshabilitado mientras la conversación está vacía, se procesa una consulta o se está recuperando (D-009).

### Mostrar mensajes (US #6)

- Usuario a la derecha, asistente a la izquierda; todos con hora local (`HH:mm`; con fecha si no es de hoy).
- Respuestas del asistente en Markdown (negritas, listas, enlaces), sin mostrar los símbolos. Los enlaces abren en otra pestaña (`target="_blank" rel="noopener noreferrer"`). El HTML generado pasa por el sanitizador de Angular (`[innerHTML]`); los mensajes del usuario y los errores se muestran como texto plano.
- La vista se desplaza al último mensaje al agregar uno y al terminar la recuperación.
- Pie fijo: "Anónimo · La IA puede cometer errores" (RNF 05).

## Criterios de aceptación

Incremento 1 (prioridades 1 y 2 de D-003):

- [x] Con el campo vacío o solo espacios, Enviar está deshabilitado; con 1001 caracteres también, y se ve "Máximo 1000 caracteres"; con 1000 se envía.
- [x] **Dado** que no hay ID guardado, **cuando** envío una consulta y la API responde `200`, **entonces** se hace `POST {chatApiUrl}/messages` con `conversation_id: null`, `retry: false` y un `request_id` UUID; veo mi mensaje y la respuesta en Markdown, y `localStorage['chat.conversation'].id` es el `conversation_id` devuelto.
- [x] Mientras se procesa: indicador visible, campo bloqueado y Cancelar en lugar de Enviar.
- [x] La segunda consulta lleva el `conversation_id` guardado y actualiza `lastActivity`.
- [x] `504 agent_timeout`, `502 agent_unavailable`, `500 internal_error`, sin conexión y 100 s agotados muestran su texto de la tabla con Reintentar; `400` muestra su texto sin Reintentar.
- [x] Un error con `conversation_id` (primera consulta) deja ese ID guardado.
- [x] Reintentar reenvía el mismo texto con `retry: true`, el `conversation_id` conocido y un `request_id` nuevo; en pantalla el mensaje del usuario aparece una sola vez y la burbuja de error se reemplaza por el resultado.
- [x] Al vencer los 100 s se aborta la petición y se llama a cancelar con su `request_id`.
- [x] Cancelar aborta la petición, llama a `POST /requests/<request_id>/cancel`, muestra "Cancelaste la consulta." sin Reintentar y desbloquea el campo; si la respuesta del cancel trae `conversation_id`, se guarda.
- [x] `404 conversation_not_found` en `POST` → se borra el ID y se reenvía una vez sin `conversation_id`; no se muestra error.
- [x] Al abrir con un ID vigente se hace `GET /conversations/<id>` y se muestran los mensajes en orden con su hora local; los de `status` `timeout`/`agent_error` se ven como error sin Reintentar.
- [x] Al abrir con un ID de más de 24 h, o con un valor corrupto, se borra la clave sin llamar a la API y se ve la conversación vacía.
- [x] `GET` con `404` → se borra el ID y se ve la conversación vacía. Con error de red → se conserva el ID y se ve el error de conexión con Reintentar, que repite el `GET`.
- [x] "Nueva conversación" está deshabilitado con la conversación vacía o durante una consulta; pide confirmación con los textos de la US #4; Cancelar no cambia nada; Confirmar borra el ID, muestra la conversación vacía y llama a `POST /conversations/<id>/close`.
- [x] Una advertencia sin Reintentar tiene la cruz y se quita al tocarla; la que tiene Reintentar no. Al recuperar, no se muestra una falla seguida de una respuesta.
- [x] Markdown: `**x**`, listas y `[a](https://…)` se ven formateados; un `<script>` o `javascript:` en la respuesta no se ejecuta.
- [x] `npm run lint`, `npm test` y `npm run build` pasan.
- [x] En el navegador, contra `docker compose up` (origen `http://localhost:4200`), en ancho de escritorio y de móvil: envío, error con n8n detenido + Reintentar, cancelar, recarga con recuperación y nueva conversación.

## Diseño

- **`chat/chat-api.service.ts`** (`providedIn: 'root'`): las cuatro llamadas con `HttpClient`, URL y `timeout` de `environment`. Tipos del contrato en `chat/chat-api.types.ts`. Devuelve `Observable`s; no conoce el estado.
- **`chat/chat-error.ts`**: función pura `HttpErrorResponse → { kind, text, retryable, conversationId? }` con la tabla de errores.
- **`chat/conversation-storage.service.ts`**: lee, guarda, toca y olvida `{id, lastActivity}`; recibe la hora por parámetro para poder probar el vencimiento.
- **`chat/chat-store.service.ts`** (`providedIn: 'root'`): estado con `signal`s (`items`, `phase: 'idle' | 'loading' | 'sending'`, `conversationId`) y acciones `restore()`, `send(text)`, `retry()`, `cancel()`, `reset()`. Es la única pieza con lógica; al ser un servicio raíz, el widget, la vista expandida y la pestaña de los incrementos siguientes comparten el mismo estado.
  - `items`: `user` · `assistant` (Markdown) · `error` (`text`, `retryable`, y qué consulta reintentar) · `notice` ("Cancelaste la consulta.").
- **Componentes** (NgModule de `chat/`, `standalone: false`): `ChatPage` (cabecera con "Nueva conversación", hilo, composer, pie) y `MessageComponent`. Confirmación con `AlertController` (ya se usaba).
- **Markdown:** dependencia nueva **`marked`** (sin dependencias propias, ~40 KB) (D-009): `marked.parse()` sincrónico + un `renderer.link` para `target/rel`, y `[innerHTML]` con el sanitizador de Angular, que quita `<script>`, manejadores y URLs `javascript:`.
- **Se elimina** lo que apunta al mock o queda fuera del MVP: `faqs.component.*`, `faq-data.ts`, `alert-service.*`, `messages.component.*`, `tipos_http.ts`, `global-styles.css` y sus specs (D-009). `backend-falso/` queda hasta que la API sea estable (D-007).
- **Estilos:** en este incremento, solo lo necesario para que se lea (burbujas izquierda/derecha, aviso centrado, error en rojo tenue) con las variables de `identidad.md`. La identidad completa es el incremento 4.
- **Descartadas:** `ngx-markdown` (trae `marked` más el módulo y `prismjs`, sin beneficio aquí); NgRx o similar (un servicio con `signal`s alcanza); `@ionic/storage` (D-005); `fetch` + `AbortController` en lugar de `HttpClient` (`unsubscribe` ya aborta la petición).

## Tareas

Incremento 1:

- [x] Backend: `POST /conversations/<id>/close` y `404` para conversaciones inactivas, con tests (D-009, `specs/backend-api-chat.md`).
- [x] `npm install` y línea base de `lint`/`test`/`build`.
- [x] Environments, tipos y `ChatApiService`.
- [x] `ConversationStorageService` y `chat-error.ts`.
- [x] `ChatStore` (enviar, errores, reintentar, cancelar, 404, recuperar, nueva conversación).
- [x] `ChatPage` y `MessageComponent` con Markdown (`marked`); borrar lo descartado.
- [x] Tests (Vitest + `HttpTestingController`): `chat-error` (tabla), `ConversationStorageService` (vencimiento, JSON corrupto), `ChatStore` (un caso por criterio de la API), `MessageComponent` (Markdown y sanitizado), `ChatPage` (botones habilitados/deshabilitados, confirmación).
- [x] Verificación en el navegador contra `docker compose up` (Pedro, 2026-12-17).
- [x] Cruz para quitar advertencias y ocultar al recuperar las fallas ya reintentadas.
- [x] Revisión con `reviewer`; cerrar esta spec y actualizar `context/estado.md`.

Incrementos siguientes (D-003; cada uno con su sección en esta spec antes de empezarlo):

- [ ] 2. Botón flotante y widget sobre una página de prueba; en móvil, pantalla completa con minimizar (flecha); aviso "Tienes una conversación en curso · Continuar donde la dejaste" (US #10 esc. 1, 2, 5; US #15 esc. 4).
- [ ] 3. Pantalla completa / reducir a ventana y abrir en pestaña propia con la misma conversación (US #10 esc. 3, 4).
- [ ] 4. Identidad visual completa según `identidad.md` y los mockups.

## Fuera de alcance

- Preguntas frecuentes y caso "sin información" (`no_info` se muestra como respuesta normal) (D-003); se retoman con el MVP estable (D-009).
- Sincronizar la conversación entre pestañas abiertas a la vez (la pestaña propia del incremento 3 la recupera por ID al abrir).
- Eliminar `backend-falso/`.

## Decisiones abiertas

Ninguna. A, B, C y D se acordaron con Pedro el 2026-12-17 (D-009); en A, además, el backend da de baja la conversación.

## Cierre

**Verificado (2026-12-17T22:00-03:00):**
- `npx ng lint`: sin errores. `npx ng test --watch=false`: 60 tests en 7 archivos (`chat-error`, `conversation-storage`, `markdown`, `message.component`, `chat-store`, `chat.page`, `app.component`), con `HttpTestingController` y temporizadores simulados para los 100 s. `npx ng build`: compila (inicial 576 kB).
- Backend: `poetry run pytest -q`, 57 pasan (incluye el cierre, D-009).
- Revisión con contexto limpio (`reviewer`). Corregido: la recuperación quedaba trabada si el ID desaparecía antes de Reintentar; una respuesta tardía del cancel podía pisar el ID de la consulta siguiente; las imágenes Markdown cargaban URLs externas (ahora se muestran como enlace); faltaban tests de Reintentar sin ID y del ID que trae el cancel; el test de CORS del cierre no probaba el preflight.

**Verificado por Pedro en el navegador (2026-12-17), contra `docker compose up`:** envío, cancelar, recarga con recuperación, nueva conversación, n8n caído y Reintentar. El agente no pudo probarlo (el sandbox no accede a Docker ni tiene navegador).

**Agregado después de la prueba (2026-12-17T22:40-03:00):** cruz para quitar advertencias y ocultar al recuperar las fallas ya reintentadas; `lint`, `test` (65) y `build` pasan. La cruz no se probó en el navegador.

**Desvíos respecto de lo planeado:**
- Cambio en el backend no previsto al escribir la spec: `POST /conversations/<id>/close` y `404` para conversaciones inactivas (D-009).
- Recuperación fallida: se muestra el texto que corresponde al error (conexión, servicio caído), no siempre el de conexión.
- Imágenes de Markdown: se muestran como enlace (no se cargan).
- Sin modo oscuro (se quitó `dark.system.css`), título y `lang="es"` en `index.html`, selector raíz `app-root` (antes chocaba con `app-chat`), variables de color en `theme/variables.scss` y estilos de cabecera en `global.scss` (por el presupuesto de 2 kB por componente).
- `request_id` con respaldo a `crypto.getRandomValues` para cuando `randomUUID` no existe (móvil por la IP de la red local, que no es contexto seguro).

**Agregado (2026-12-17T23:00-03:00):** campo gris oscuro mientras está bloqueado (test en `chat.page.spec.ts`).

**Verificado por Pedro (2026-12-17T23:30-03:00):** la cruz para quitar advertencias y el campo gris, en el navegador, con el agente real.

**Pendiente:** incrementos 2 a 4; con el MVP estable, eliminar `backend-falso/` (D-007) y retomar preguntas frecuentes (D-009).
