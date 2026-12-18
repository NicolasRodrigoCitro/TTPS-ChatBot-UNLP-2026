# Interfaz de chat contra la API real

- **Estado:** incremento 1 terminado (probado por Pedro en el navegador). Incremento 2 terminado (probado por Pedro en el navegador); ajustes del 2026-12-17 y pantalla completa implementados, sin probar en el navegador. Incremento 3 (pestaña propia) implementado, sin probar en el navegador. Identidad (4) pendiente
- **Creada:** 2026-12-17T21:00-03:00 · **Actualizada:** 2026-12-17T23:20-03:00
- **Relacionado:** US #2, #3, #4, #6, #8, #14, #15 (incremento 1) · US #10 (incrementos 2 a 4), US #15 esc. 4 (incremento 2) · D-003, D-004, D-005, D-008, D-009, D-010, D-011, D-012 · `specs/backend-api-chat.md` (contrato)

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

- [x] 2. Botón flotante y widget sobre una página de prueba; en móvil, pantalla completa con minimizar (flecha); aviso de conversación en curso (US #10 esc. 1, 2, 5; US #15 esc. 4). Ver "Incremento 2".
- [x] 3. Pantalla completa / reducir a ventana (ver "Ajustes del incremento 2") y abrir en pestaña propia con la misma conversación (US #10 esc. 3, 4). Ver "Incremento 3".
- [ ] 4. Identidad visual completa según `identidad.md` y los mockups.

## Incremento 2: botón flotante y widget

Acordado con Pedro el 2026-12-17 (D-010). Cubre US #10 esc. 1, 2 y 5 y US #15 esc. 4. Los botones de pantalla completa y pestaña propia (US #10 esc. 3 y 4) son del incremento 3; la identidad completa, del 4.

### Requisitos y reglas

- **Página de prueba** (US #10 regla 7, D-004.2): la ruta `''` muestra una página genérica ("Facultad de Informática" · "Página de prueba del asistente" y texto de relleno), sin copiar Gestión Docente (D-004.1). El chat deja de ser la página de la ruta: solo se abre desde el botón flotante. La ruta del chat a pantalla completa se crea en el incremento 3.
- **Móvil y escritorio** (D-010.1): es móvil si la ventana mide menos de 768 px de ancho **o** menos de 560 px de alto (`@media (max-width: 767.98px), (max-height: 559.98px)`); si no, escritorio. Se resuelve con CSS: al cambiar el tamaño con el chat abierto, la vista se adapta sola.
- **Botón flotante** (D-004.2, D-010.3): aparece en todas las páginas, abajo a la derecha, siempre que el asistente esté cerrado; con el asistente abierto se oculta (el widget ocupa su lugar) y vuelve al minimizar.
  - Sin conversación en curso: en escritorio, el botón redondo con la burbuja "¿Necesitas ayuda?" / "Pregúntale al asistente"; en móvil, solo el botón redondo.
  - Con conversación en curso: en escritorio, la burbuja "Tienes una conversación en curso" / "Continuar donde la dejaste" y un punto en el botón (US #10 esc. 5, US #15 esc. 4, mockup `desktop-boton-en-curso`); en móvil, una barra a lo ancho con el avatar, "Asistente virtual" / "Toca para continuar donde lo dejaste" y una flecha hacia arriba (mockup `mobile-minimizado`, D-010.2).
  - **Conversación en curso:** hay un ID guardado (`ChatStore.conversationId`) o hay mensajes en pantalla, incluida una consulta que se está procesando. Después de "Nueva conversación" deja de haberla.
- **Widget (escritorio)** (US #10 esc. 1): ventana en la misma página, abajo a la derecha a 24 px de los bordes, de 380 × 640 px con alto máximo `100vh − 48px`. Encabezado "Asistente virtual" con "Nueva conversación" y "Minimizar" (flecha hacia abajo) a la derecha. Los botones del incremento 3 irán entre esos dos.
- **Móvil** (US #10 esc. 2, D-004.2): el chat ocupa toda la pantalla, con la flecha hacia abajo a la izquierda del encabezado y "Nueva conversación" a la derecha (mockup `mobile-respuesta`).
- **Minimizar** (US #10 regla 4): cierra la ventana y conserva todo: la conversación, una consulta en curso (sigue y su respuesta se ve al volver a abrir), el texto a medio escribir y el desplazamiento. La vista del chat se crea al abrir por primera vez y después solo se oculta, con `visibility: hidden` e `inert` (no `display: none`, para que siga desplazándose); al volver a abrir se desplaza al último mensaje (D-010.4).
- **Recuperación** (D-010.5): al cargar la página, el botón flotante llama a `ChatStore.restore()`; los casos `200`, `404` y error de red son los del incremento 1. Así el aviso de conversación en curso sale del mismo estado y la conversación ya está cargada al abrir.
- **Accesibilidad:**
  - El widget es `role="dialog"` con `aria-labelledby` al título "Asistente virtual"; en móvil, además, `aria-modal="true"` y el resto de la página queda `inert` mientras está abierto.
  - Al abrir, el foco va al campo de consulta; si está bloqueado (consulta en curso o recuperación fallida), al título.
  - Al minimizar, el foco vuelve al botón flotante.
  - Escape minimiza si el foco está dentro del widget. La confirmación de "Nueva conversación" es una alerta de Ionic fuera del widget: su Escape solo la cierra a ella.
  - Botón flotante: `aria-expanded`, `aria-controls` y la etiqueta "Abrir asistente virtual", o "Continuar la conversación con el asistente virtual" si hay una en curso. Minimizar: "Minimizar asistente".

### Criterios de aceptación

- [x] La ruta `''` muestra la página de prueba con el botón flotante; en escritorio se ve la burbuja "¿Necesitas ayuda? / Pregúntale al asistente".
- [x] En escritorio (≥ 768 × 560 px), el botón abre el widget de 380 px en la misma página, con "Asistente virtual", "Nueva conversación" y "Minimizar"; el botón flotante se oculta.
- [x] En móvil (ancho < 768 px o alto < 560 px), el chat se abre a pantalla completa con la flecha hacia abajo a la izquierda.
- [x] Minimizar oculta el chat y muestra el botón flotante. Si se minimiza durante una consulta, la consulta sigue; al volver a abrir se ve el indicador o la respuesta, y el texto a medio escribir sigue en el campo.
- [x] Con una conversación en curso y el asistente cerrado, el botón muestra "Tienes una conversación en curso · Continuar donde la dejaste" (escritorio) o la barra "Asistente virtual · Toca para continuar donde lo dejaste" (móvil). Sin conversación, o después de "Nueva conversación", no.
- [x] Al cargar la página con un ID vigente se hace `GET /conversations/<id>` sin abrir el chat, y el aviso de conversación en curso aparece; con `404` se borra el ID y el aviso no aparece.
- [x] Al abrir, el foco está en el campo de consulta (o en el título si el campo está bloqueado); al minimizar, en el botón flotante. Escape dentro del widget minimiza. El botón flotante tiene `aria-expanded` y la etiqueta según haya conversación en curso.
- [x] Tests (Vitest): lanzador (abrir, minimizar, foco, Escape, textos y etiquetas del aviso, recuperación al cargar) y botón Minimizar de `ChatPage`. Los 65 tests anteriores siguen pasando.
- [x] `npm run lint`, `npm test` y `npm run build` pasan.
- [x] En el navegador (Pedro), contra `docker compose --profile llm up`, en ancho de escritorio y de móvil: abrir, enviar, minimizar durante la consulta y volver, aviso en curso tras recargar, nueva conversación, Escape y foco.

### Diseño

- **`chat/chat.module.ts`** (`ChatModule`): declara y exporta `ChatPage`, `MessageComponent` y `AssistantLauncherComponent`. Se elimina `chat-routing.module.ts`. `AppModule` importa `ChatModule` (el chat deja de cargarse en diferido: tiene que estar en todas las páginas).
- **`app.component.html`**: `<app-assistant-launcher />` después del `ion-router-outlet`.
- **`demo/`** (`DemoPageModule`, diferido en la ruta `''`): la página de prueba.
- **`chat/assistant-launcher.component.*`**: botón flotante y contenedor del widget. Estado local `open` y `mounted` (`signal`); `inProgress` es un `computed` sobre `ChatStore`. Llama a `restore()` en `ngOnInit`. Al abrir desplaza al final y mueve el foco, y al minimizar devuelve el foco, con `afterNextRender`. `mobile` sale de un `matchMedia` con la misma consulta que el CSS (sin `matchMedia`, escritorio) y se usa para `aria-modal` y para dejar `inert` a los hermanos del lanzador en móvil. En el incremento 3 se agrega un estado más (`expanded`) en este mismo componente.
- **`ChatPage`**: `minimizable = input(false)` y `minimize = output()`; `focus()` y `scrollToBottom()` para el lanzador. El encabezado pasa a una sola fila flexible: el botón Minimizar va primero en el DOM y el CSS lo ordena a la derecha en escritorio y a la izquierda en móvil. Su lógica y la de `ChatStore` no cambian.
- **Estilos**: los del lanzador, el widget y el encabezado en `global.scss` (el presupuesto por componente es de 2 kB).

### Tareas

- [x] `ChatModule`, `DemoPage` y rutas.
- [x] `AssistantLauncherComponent` (botón, aviso, widget, móvil, foco, Escape).
- [x] Minimizar y foco en `ChatPage`; encabezado.
- [x] Tests del lanzador y de `ChatPage`.
- [x] `lint`, `test` y `build`.
- [x] Revisión con `reviewer`; actualizar esta spec y `context/estado.md`.
- [x] Prueba en el navegador (Pedro).

**Cierre del incremento 2 (2026-12-17T21:30-03:00):**
- **Verificado:** `npx ng lint` sin errores; `npx ng test --watch=false`, 76 tests en 8 archivos (65 anteriores + 9 del lanzador + 2 de `ChatPage`); `npx ng build` compila sin avisos (inicial 670 kB, antes 576: el chat ya no es diferido). `ChatStore` no cambió.
- **No verificado (sin navegador en el sandbox):** el CSS de escritorio y móvil (qué aviso se ve en cada tamaño, el widget de 380 px, la pantalla completa, la flecha a la izquierda), el desplazamiento al volver a abrir, `inert` real y el Escape con la alerta abierta. En jsdom el encabezado de Ionic queda invisible (sin hidratar), así que el foco en el título se prueba espiando `focus()`.
- **Revisión (`reviewer`):** sin bloqueantes. Corregido: con `display: none` la respuesta que llegaba minimizado podía quedar fuera de la vista al volver (ahora `visibility: hidden` + `inert` y desplazamiento al abrir); `aria-modal` sin atrapar el foco (ahora la página queda `inert` en móvil); `matchMedia` sin comprobar; referencia a un `theme/assistant.scss` inexistente.
- **Verificado por Pedro en el navegador (2026-12-17):** las pruebas de escritorio y móvil de la lista funcionaron.
- **Aceptado:** en escritorio, Minimizar va primero en el orden de tabulación aunque se vea a la derecha (un solo botón para los dos tamaños).
- **Desvíos:** estilos en `global.scss` (no en un archivo aparte); se suman `inert` y el desplazamiento al abrir.

## Ajustes del incremento 2 y pantalla completa (2026-12-17)

Pedidos por Pedro después de probar el incremento 2 (D-011). La pantalla completa adelanta la US #10 esc. 3 (incremento 3); la pestaña propia sigue pendiente.

### Requisitos

- **Aviso breve (escritorio):** la burbuja del botón flotante ("¿Necesitas ayuda?…" o "Tienes una conversación en curso…") se ve 5 s cuando el botón aparece (al cargar la página y al minimizar) o cuando cambia el aviso, y después se desvanece. Reaparece mientras el puntero está sobre el botón o el botón tiene el foco del teclado. Oculta no recibe clics (solo el círculo es clicable); visible, se puede pasar del círculo a la burbuja sin que se oculte. En móvil la barra de conversación en curso se ve siempre.
- **Pantalla completa (escritorio, US #10 esc. 3):** en el encabezado, entre "Nueva conversación" y "Minimizar", el botón "Pantalla completa" (`maximize-2`) agranda el widget a toda la ventana; ahí pasa a "Reducir a ventana" (`minimize-2`) y lo devuelve al tamaño del widget. A pantalla completa el chat es modal (`aria-modal`, página `inert`). Minimizar conserva el modo: al volver a abrir sigue como estaba. En móvil el botón no se muestra (ya es pantalla completa).
- **Animaciones sutiles:**
  - Botones (encabezado, Enviar, Cancelar, Reintentar, botón flotante): al pasar el puntero, un poco más de brillo o fondo y de tamaño; al presionar, se achican levemente.
  - Enviar: al pasar el puntero, el ícono se mueve un poco hacia arriba a la derecha.
  - Campo de consulta: con el foco, borde rojo con halo y cursor de texto rojo que titila (el parpadeo propio solo donde el navegador soporta `caret-animation: manual`; si no, queda el parpadeo nativo, para no duplicarlo).
  - Ventana: al abrir aparece con un leve desplazamiento hacia arriba y escala desde la esquina; al minimizar, al revés; pantalla completa y reducir animan el tamaño. El botón flotante aparece con una leve escala.
  - Mensajes, avisos, indicadores y el estado vacío (también tras "Nueva conversación") entran con un leve desplazamiento.
  - Con `prefers-reduced-motion: reduce` no hay animaciones ni transiciones.

### Criterios de aceptación

- [x] El aviso tiene la clase `peek` al cargar y la pierde a los 5 s; con una conversación guardada se ve "en curso" al cargar; al minimizar vuelve a verse (tests con temporizadores simulados).
- [ ] En el navegador: el aviso se desvanece, reaparece con hover o Tab sobre el botón, y no se puede clicar oculto.
- [x] "Pantalla completa" alterna con "Reducir a ventana", agrega la clase `expanded`, `aria-modal` e `inert` en la página; minimizar y volver a abrir conserva el modo (tests).
- [ ] En el navegador: la ventana pasa a toda la pantalla y vuelve con animación, sin perder la conversación ni el desplazamiento; en móvil no aparece el botón.
- [ ] En el navegador: las animaciones de botones, Enviar, cursor, abrir/minimizar y mensajes se ven sutiles; con movimiento reducido del sistema no hay animaciones.
- [x] `npm run lint`, `npm test` (80) y `npm run build` pasan.

### Diseño

- `AssistantLauncherComponent`: `expanded` y `peek` (`signal`s), `modal = mobile || expanded`; un `effect` llama a `notify()` (peek 5 s, `PEEK_MS`) cuando el botón está visible y cambia `open` o `inProgress`.
- `ChatPage`: `expandable`/`expanded` (`input`) y `toggleExpanded` (`output`).
- Todo el CSS (aviso, pantalla completa, animaciones, `prefers-reduced-motion`) en `global.scss`. El parpadeo del cursor anima `caret-color`.
- `inert` solo se aplica (y se quita) a los hermanos que el lanzador volvió inertes, nunca a los overlays de Ionic.
- **Revisión (`reviewer`):** sin bloqueantes. Corregido: parpadeo doble del cursor, hover perdido en el hueco entre círculo y burbuja, `inert` que podía alcanzar la alerta de "Nueva conversación", test del aviso sin comprobar el borde del plazo, fechas en UTC con zona `-03:00`.

## Incremento 3: pestaña propia

Acordado con Pedro el 2026-12-17 (D-012). Cubre la US #10 esc. 4 (releída el 2026-12-17: sin contradicciones con esta sección). Mockups: `desktop-widget-respuesta` (orden de los botones), `desktop-expandido-*` y `desktop-pestana`. Ícono `external-link` (`identidad.md`).

### Requisitos y reglas

- **Botón "Abrir en otra pestaña"** (escritorio): en el encabezado del widget, en el orden del mockup (Nueva conversación, Abrir en otra pestaña, Pantalla completa, Minimizar); también a pantalla completa. En móvil no se muestra. Abre `/asistente` en una pestaña nueva (`window.open(…, '_blank', 'noopener')`), minimiza el widget y lo bloquea enseguida, sin esperar a que la pestaña cargue (si no se anuncia en 10 s, se desbloquea). Deshabilitado mientras se procesa una consulta o se recupera la conversación (D-012.3).
- **Ruta `/asistente`** (como el mockup), diferida (`AssistantPageModule`): `ChatPage` a toda la ventana con solo "Nueva conversación" (sin Minimizar, Pantalla completa, Abrir en otra pestaña ni preguntas frecuentes). Sin botón flotante: `AppComponent` no crea el lanzador en rutas con `data: { assistantLauncher: false }`, ni antes de la primera navegación (para que no aparezca un instante al cargar).
- **Misma conversación:** la pestaña comparte `localStorage`; `ChatPage` llama a `restore()` (reglas del incremento 1). Sin ID guardado o vencido, conversación vacía.
- **Página original bloqueada** (D-012.1): mientras la pestaña propia está abierta, el widget de la página original queda cerrado (si estaba abierto, se minimiza) y el botón flotante, bloqueado: atenuado, `aria-disabled`, tocarlo no abre nada y su etiqueta es "El asistente virtual está abierto en otra pestaña". Aviso en escritorio: "El asistente está abierto en otra pestaña · Ciérrala para continuar aquí" (con el aviso breve de D-011.1); en móvil, la barra "Asistente virtual · Abierto en otra pestaña" (sin flecha). Vale también si `/asistente` se abre escribiendo la dirección, y si la página original se recarga con la pestaña abierta.
- **Sincronización al cerrar la pestaña** (D-012.2): la página original se desbloquea y vuelve a leer el ID de `localStorage` y la conversación del servidor (`ChatStore.refresh()`): continúa la conversación que dejó la pestaña, la nueva que inició, o queda vacía si la borró. Si en ese momento la página original tiene una consulta en curso (solo posible si `/asistente` se abrió a mano), no se interrumpe y no se sincroniza.
- **Cómo se detecta:** la pestaña propia toma un lock web (`navigator.locks`, nombre `chat.assistant-tab`) que el navegador libera al cerrarla (aunque se cierre de golpe) y lo anuncia por `BroadcastChannel`; la página original pide el mismo lock y se desbloquea cuando se le concede. Web Locks exige contexto seguro (`localhost` o HTTPS): sin él (p. ej., por la IP de la red local) la página original no se bloquea (D-012.4).
- **Foco:** al terminar de cargar la pestaña (fin de la recuperación), el campo de consulta; si la recuperación falló, el título.
- **Títulos:** "Asistente virtual · Facultad de Informática" en `/asistente`; "Página de prueba · Facultad de Informática" en `''`.
- **Accesibilidad:** el botón tiene `aria-label` y `title` "Abrir en otra pestaña". En la pestaña, el chat es el contenido de la página (sin `role="dialog"` ni `inert`), con el `h1` "Asistente virtual".

### Criterios de aceptación

- [x] Con `detachable`, el encabezado muestra "Abrir en otra pestaña" justo después de "Nueva conversación"; al tocarlo llama a `window.open('/asistente', '_blank', 'noopener')` y emite `detach`; durante una consulta está deshabilitado (test de `ChatPage`). En el widget, tocarlo minimiza y devuelve el foco al botón flotante (test del lanzador).
- [x] `/asistente` muestra el chat con "Asistente virtual" y "Nueva conversación", sin Minimizar, Pantalla completa, Abrir en otra pestaña ni `role="dialog"`; sin ID, vacía y sin llamar a la API; con ID, `GET /conversations/<id>`; al terminar la carga, foco en el campo; al destruirse libera el lock (tests de `AssistantPage`).
- [x] El botón flotante no se crea antes de la primera navegación ni en `/asistente`; sí en `''`. Títulos de las dos rutas (tests de `AppComponent`).
- [x] Con la pestaña propia abierta, el widget se minimiza y el botón flotante queda bloqueado con su etiqueta y aviso; al cerrarse, se desbloquea y trae la conversación que dejó la pestaña (tests del lanzador con un doble del servicio).
- [x] `AssistantTabService` bloquea al tomarse el lock, detecta una pestaña ya abierta al cargar y libera al cerrarse; sin `navigator.locks` no bloquea (tests con un `LockManager` simulado y `BroadcastChannel` real).
- [x] Deshabilitado también durante la recuperación; el foco va al título si la recuperación falla; una URL desconocida no oculta el botón flotante; una pestaña que se cierra antes de obtener el lock no se anuncia (tests).
- [x] `ChatStore.refresh()` vuelve a leer el ID y la conversación (o queda vacía) y no interrumpe una consulta en curso (tests).
- [x] Los 80 tests anteriores siguen pasando (100 en total); `npm run lint`, `npm test` y `npm run build` pasan.
- [ ] En el navegador (Pedro), contra `docker compose --profile llm up` (ver la lista en "Cierre del incremento 3").

### Diseño

- **`chat/assistant-tab.service.ts`** (`AssistantTabService`, raíz): `hold()` (pestaña propia: toma el lock y anuncia por `BroadcastChannel`; devuelve la función que lo libera), `watch()` (página original: `locks.query()` al cargar y el mensaje del canal → `openElsewhere = true` y pide el lock; al concederse, `false`), `expectOpening()` (bloqueo inmediato al tocar el botón, con plazo de 10 s para el anuncio).
- **`assistant/`** (`AssistantPageModule`, diferido en `asistente`, con `title` y `data: { assistantLauncher: false }`): `AssistantPage` con `<app-chat class="ion-page" />`; llama a `hold()` y lo libera al destruirse; `afterRenderEffect` para el foco cuando `phase` deja de ser `loading`.
- **`ChatPage`**: `detachable` (`input`), `detach` (`output`), `canDetach` y `openInNewTab()` (URL con `LocationStrategy.prepareExternalUrl`).
- **`AssistantLauncherComponent`**: `elsewhere = tab.openElsewhere`; un `effect` minimiza al bloquearse y llama a `store.refresh()` al desbloquearse; `show()` no abre si está bloqueado; `watch()` en `ngOnInit`.
- **`ChatStore.refresh()`**: si no hay consulta en curso, cambia de época (descarta una recuperación anterior), vacía la pantalla y repite la recuperación.
- **`AppComponent`**: `showLauncher` (`signal`) según `data.assistantLauncher` de la ruta activa, actualizado en cada `NavigationEnd`, `NavigationError` y `NavigationCancel`.
- **CSS** (`global.scss`): `.locked` en el botón flotante; `.detach` oculto en móvil, como `.expand`.

### Tareas

- [x] Acordar la sección (D-012).
- [x] `AssistantTabService` y `ChatStore.refresh()`.
- [x] Ruta `/asistente`, `AssistantPage`, títulos y lanzador oculto en la ruta.
- [x] Botón en `ChatPage`; bloqueo y sincronización en el lanzador; estilos.
- [x] Tests.
- [x] `lint`, `test` y `build`.
- [x] Revisión con `reviewer`; actualizar esta spec y `context/estado.md`.
- [ ] Prueba en el navegador (Pedro).

**Cierre del incremento 3 (2026-12-17T23:20-03:00):**
- **Verificado:** `npx ng lint` sin errores; `npx ng test --watch=false`, 100 tests en 10 archivos (80 anteriores + 20); `npx ng build` compila (inicial 681 kB; `/asistente` es un chunk diferido).
- **No verificado (sin navegador en el sandbox):** Web Locks y `BroadcastChannel` entre pestañas reales (en los tests, un `LockManager` simulado), el CSS del botón bloqueado y del encabezado, el título de la pestaña y el foco real.
- **Revisión (`reviewer`):** sin bloqueantes. Corregido: el hueco entre tocar el botón y el anuncio de la pestaña (permitía reabrir el widget y enviar; ahora se bloquea enseguida); círculo vacío en la barra móvil bloqueada (ahora se oculta); una URL desconocida dejaba la página sin botón flotante; una pestaña cerrada antes de obtener el lock igual se anunciaba; faltaban tests (deshabilitado al recuperar, foco al título).
- **Limitaciones aceptadas:** si se abre `/asistente` dos veces (p. ej. desde un marcador), las dos pestañas funcionan sin sincronizarse entre sí; la página original sigue bloqueada hasta cerrar ambas. Al recargar la pestaña propia, la página original se desbloquea un instante (un `GET` de más). `refresh()` descarta los avisos locales ("Cancelaste la consulta.", errores sin Reintentar): muestra lo guardado en el servidor.
- **Desvíos:** el botón es un `<button>` con `window.open` (no un enlace, para poder deshabilitarlo); la detección con Web Locks y el bloqueo (D-012) reemplazan la propuesta inicial de dos vistas sin sincronizar.
- **Para probar en el navegador (Pedro)**, contra `docker compose --profile llm up`, desde `http://localhost:4200` (Web Locks necesita `localhost`):
  1. Escritorio, widget abierto con una conversación: "Abrir en otra pestaña" está entre "Nueva conversación" y "Pantalla completa" (también a pantalla completa). Al tocarlo se abre `/asistente` con la misma conversación, título "Asistente virtual · Facultad de Informática", sin botón flotante, solo con "Nueva conversación" y el foco en el campo.
  2. En la pestaña original: widget minimizado, botón flotante atenuado con "El asistente está abierto en otra pestaña · Ciérrala para continuar aquí"; tocarlo no abre nada.
  3. Enviar una consulta en la pestaña nueva y cerrarla: la original se desbloquea y, al abrir el widget, muestra esa consulta y su respuesta.
  4. Repetir con "Nueva conversación" en la pestaña nueva (la original queda vacía) y sin conversación previa (la pestaña nueva se ve vacía).
  5. Durante una consulta y durante "Recuperando tu conversación…", el botón está deshabilitado.
  6. Recargar la página original con la pestaña abierta: sigue bloqueada. Cerrar la pestaña con Ctrl+W: se desbloquea.
  7. Ancho de móvil (< 768 px): el botón no aparece en el widget; con la pestaña abierta, la barra móvil dice "Asistente virtual · Abierto en otra pestaña", sin círculo. `/asistente` en ancho móvil se ve a pantalla completa.
  8. La página de prueba tiene el título "Página de prueba · Facultad de Informática".

## Fuera de alcance

- Preguntas frecuentes y caso "sin información" (`no_info` se muestra como respuesta normal) (D-003); se retoman con el MVP estable (D-009).
- Sincronizar en vivo dos vistas del chat abiertas a la vez. La pestaña propia del incremento 3 lo evita bloqueando la página original y sincronizando al cerrarse (D-012).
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
