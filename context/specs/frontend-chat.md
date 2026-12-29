# Interfaz de chat

- **Estado:** implementada. Falta parte de la prueba en el navegador (ver [Sin probar](#sin-probar)).
- **Creada:** 2026-12-17T21:00-03:00 · **Actualizada:** 2026-12-29T20:00-03:00
- **Relacionado:** US #2, #3, #4, #6, #7, #8, #10, #14, #15, #18 · D-003 a D-005, D-008 a D-011, D-013 a D-016, D-019, D-026 · preguntas frecuentes en [faq.md](faq.md) · contrato de la API en [backend-api-chat.md](backend-api-chat.md)

Describe el comportamiento actual. El historial (incrementos, tareas, revisiones) está en git: `git log --follow -- context/specs/frontend-chat.md`.

## Objetivo

El estudiante abre el asistente desde un botón flotante, envía consultas a `backend-flask`, ve el procesamiento, cancela, recibe errores específicos con Reintentar, lee las respuestas en Markdown, recupera su conversación al volver (24 h) e inicia una nueva con confirmación.

## Chat

### Configuración

`src/environments/`: `chatApiUrl` (`http://localhost:5000/api/v1/chat`) y `chatRequestTimeoutMs` (360 000). Producción usa los mismos valores porque la demo es local (D-003). Ninguna URL fuera de `environments/` (RNF 03).

### Envío (US #2)

- Enviar está deshabilitado si el texto recortado está vacío o supera 1000 caracteres. Con más de 1000 se ve "Máximo 1000 caracteres" y el contador `n/1000`; el texto no se trunca.
- Se envía el texto recortado. Enter envía; Shift+Enter hace salto de línea.
- Cada envío y cada reintento lleva un `request_id` nuevo. Usa `crypto.randomUUID()`, con respaldo a `crypto.getRandomValues` si la página no está en un contexto seguro (móvil por la IP de la red local).
- Al enviar aparecen la burbuja del usuario y "Procesando tu consulta…", el campo se bloquea ("Esperando respuesta…") y Enviar se reemplaza por Cancelar (D-004.5).
- Con `200` se guarda el `conversation_id` y se agrega la respuesta.

### Errores y Reintentar (US #3, D-004.7, D-008)

| Causa | Texto | Reintentar |
|---|---|---|
| `agent_timeout` | "No pudimos procesar tu consulta en este momento." | Sí |
| `agent_unavailable`, `internal_error`, otro `5xx` | "Servicio de la Facultad fuera de servicio. No pudimos procesar tu consulta en este momento: haz otra consulta o inténtalo más tarde." | Sí |
| Sin respuesta (status 0, CORS) o 6 minutos agotados | "No pudimos conectarnos con el asistente. Revisa tu conexión e inténtalo de nuevo." | Sí |
| `invalid_request`, `invalid_message`, otro `4xx` | "No pudimos procesar tu consulta en este momento." | No |
| `request_cancelled` (409) | Ninguno (ya se mostró "Cancelaste la consulta.") | — |
| `conversation_not_found` en `POST` | Ninguno: se olvida el ID y se reenvía una vez sin `conversation_id` ni `retry` (D-008.3) | — |

- Si el error trae `conversation_id`, se guarda, aunque fuera la primera consulta.
- **Reintentar** quita la burbuja de error y reenvía el mismo texto con `retry: true` y el `conversation_id` conocido, sin duplicar el mensaje del usuario. Si no hay ID (falló la conexión en la primera consulta), va con `retry: false`, porque el servidor no puede saber a qué conversación pertenece. Solo lo ofrece la última burbuja de error, si no hay otra consulta después.
- Una burbuja de error sin Reintentar tiene una cruz que la quita de la pantalla. Es solo visual: al recargar vuelve a aparecer.
- A los 6 minutos el frontend aborta y además llama a cancelar.

### Cancelar (US #14, D-004.6)

- Aborta la petición (`unsubscribe`), muestra el aviso centrado "Cancelaste la consulta.", desbloquea el campo y llama a `POST /requests/<request_id>/cancel`. Si responde un `conversation_id` y no había uno, se guarda. Si la llamada falla, se ignora.
- Sin Reintentar. La siguiente consulta sigue en la misma conversación.

### Persistencia y recuperación (US #8, #15, D-005, D-010.5)

- `localStorage`, clave `chat.conversation`: `{"id": "<uuid>", "lastActivity": <epoch ms>}`. `lastActivity` se actualiza con cada envío.
- La recuperación se hace al cargar la página, no al abrir el asistente. Sin clave, con JSON inválido o con más de 24 h sin actividad, se borra la clave y la conversación queda vacía, sin llamar a la API.
- Con un ID vigente, `GET /conversations/<id>`:
  - `200`: mensajes en orden. Los `timeout` y `agent_error` se ven como error sin Reintentar, salvo que después haya una respuesta: en ese caso no se muestran.
  - `404`: se olvida el ID, sin error.
  - Otro `4xx`: igual que `404`.
  - Error reintentable (`5xx`, sin conexión o tiempo agotado): se conserva el ID y se muestra el texto que corresponde, con Reintentar, que repite la recuperación. Mientras tanto no se puede enviar.
- Una consulta cancelada se recupera como mensaje del usuario sin respuesta ni aviso (aceptado).

### Conversación vacía y "Nueva conversación" (US #4, D-009)

- Vacía: "¿En qué puedo ayudarte?" y "Consulta sobre cursadas, finales, cartelera y trámites de la Facultad de Informática." No se guarda como mensaje.
- "Nueva conversación" pide confirmación con los textos de la US #4 esc. 3. Confirmar borra la clave, vacía la pantalla y, si había ID, llama a `POST /conversations/<id>/close` sin esperar ni reintentar.
- Está deshabilitado con la conversación vacía, durante una consulta y durante la recuperación.

### Mensajes (US #6)

- Usuario a la derecha y asistente a la izquierda, con hora local `HH:mm` (y fecha si no es de hoy).
- Las respuestas se muestran en Markdown (`marked`) y pasan por el sanitizador de Angular (`[innerHTML]`). Los enlaces abren en otra pestaña. Las imágenes se muestran como enlace, para no cargar URLs externas. Los mensajes del usuario y los errores son texto plano.
- La vista se desplaza al último mensaje al agregar uno y al terminar la recuperación.
- Pie fijo: "Anónimo · La IA puede cometer errores" (RNF 05).

### Preguntas frecuentes (US #18, D-016, D-026; en la rama `feature/faq`)

- Se piden una vez, al montarse el chat (`GET /faqs`). Sin preguntas o con error: no hay sección, chips ni panel, y la bienvenida no invita a elegir.
- **Conversación vacía:** debajo de "¿En qué puedo ayudarte?", "Preguntas frecuentes" con una tarjeta por pregunta (en pantalla completa de escritorio, en dos columnas).
- **Con mensajes:** la bienvenida fija es la primera burbuja del hilo, fuera de la región que anuncia el lector de pantalla, y no se guarda (tampoco aparece sobre una recuperación fallida): "¡Hola! Soy el asistente virtual…" y, si hay preguntas, "Elige una pregunta frecuente o escribe la tuya." Sobre el campo de consulta, una fila de chips (se desplaza a lo ancho) y "Ver todas", que abre una hoja inferior propia de la página (no `<dialog>` ni `ion-modal`): cruz, fondo y Escape la cierran, sin minimizar el widget. Mientras está abierta, lo de atrás es inerte; al cerrarla, el foco vuelve a "Ver todas" (o al campo, si se eligió una pregunta). En pantalla completa de escritorio, en lugar de chips hay un panel lateral; en móvil, siempre chips.
- **Elegir una pregunta:** `POST /faqs/<id>/ask` (fase `asking`, que bloquea como un envío, sin "Procesando"). El par llega del servidor y se muestra marcado: "Pregunta frecuente" sobre la respuesta, en Markdown. Errores: `faq_not_found` avisa "Esa pregunta frecuente ya no está disponible. Elige otra o escribe tu consulta." sin Reintentar y vuelve a pedir la lista; `conversation_not_found` olvida el ID y repite sin conversación (como D-008.3); sin conexión o `5xx`, Reintentar vuelve a elegirla.
- **"Preguntar sobre esto"** debajo de esa respuesta: muestra "Sobre: ¿…?" encima del campo, con una cruz para quitarla (mientras está, no se ven los chips). La consulta siguiente lleva `faq_id` y la referencia desaparece; Reintentar repite el mismo `faq_id`. Si el servidor responde `conversation_not_found`, la consulta se reenvía en una conversación nueva sin `faq_id`. "Nueva conversación" y elegir otra pregunta quitan la referencia. Si la conversación se pierde, los pares anteriores dejan de ofrecer el botón (sus preguntas no son de la conversación nueva).
- Elegir y "Preguntar sobre esto" se deshabilitan durante una consulta, la recuperación o si la recuperación falló.

## Botón flotante y ventana

- **Página de prueba:** la ruta `''` muestra una página genérica, sin copiar Gestión Docente (D-004.1). El asistente está en `AppComponent`, sobre todas las páginas.
- **Móvil:** menos de 768 px de ancho o menos de 560 px de alto, resuelto con CSS (D-010.1).
- **Botón flotante:** abajo a la derecha, siempre que el asistente esté cerrado. Sus avisos:

| Situación | Escritorio | Móvil |
|---|---|---|
| Sin conversación | "¿Necesitas ayuda?" / "Pregúntale al asistente" | Solo el botón |
| Conversación en curso (hay ID guardado o mensajes) | "Tienes una conversación en curso" / "Continuar donde la dejaste" | Barra "Asistente virtual" / "Toca para continuar donde lo dejaste" |
| Respuesta sin ver | "El asistente te respondió" / "Toca para ver la respuesta" | "Te respondió: toca para ver la respuesta" |
| Error sin ver | "No pudimos responder tu consulta" / "Toca para ver el detalle" | "No pudo responder: toca para ver el detalle" |

- **Aviso breve (D-011.1):** en escritorio se ve 5 s al aparecer el botón o cambiar el aviso, y después solo con hover o foco. Oculto no recibe clics. En móvil la barra es fija.
- **Respuesta sin ver (D-015):** una consulta que termina con el asistente minimizado queda "sin ver" hasta abrirlo, y muestra el punto blanco. Una región `role="status"` la anuncia; la etiqueta del botón no cambia, para no leerla dos veces. No cuentan las respuestas con el asistente abierto, las recuperadas ni las canceladas.
- **Widget (escritorio):** 380 × 640 px (alto máximo `100vh − 48px`), a 24 px de los bordes. Encabezado con "Nueva conversación", "Pantalla completa" (o "Reducir a ventana") y "Minimizar". En pantalla completa, el hilo es una columna centrada de 820 px.
- **Móvil:** siempre a pantalla completa, con la flecha de minimizar a la izquierda y "Nueva conversación" a la derecha.
- **Minimizar (US #10 regla 4):** conserva la conversación, la consulta en curso, el texto a medio escribir y el modo de pantalla completa. La vista se crea al abrir por primera vez y después se oculta con `visibility: hidden` e `inert`, no con `display: none`: así sigue desplazándose. Al abrir se desplaza al último mensaje.
- **Sin pestaña propia** (D-013).

### Accesibilidad

- La ventana es `role="dialog"` con `aria-labelledby`. En móvil y a pantalla completa es modal (`aria-modal`) y el resto de la página queda `inert`, salvo los overlays de Ionic.
- Al abrir, el foco va al campo de consulta, o al título si está bloqueado. Al minimizar vuelve al botón flotante. Escape minimiza si el foco está en la ventana; con la confirmación abierta solo la cierra a ella.
- Botón flotante: `aria-expanded`, `aria-controls` y la etiqueta "Abrir asistente virtual" o "Continuar la conversación con el asistente virtual".
- Todos los botones tienen `:focus-visible`. Contraste AA: 4,5:1 en texto y 3:1 en íconos y bordes de controles activos.
- Aceptado: en escritorio Minimizar va primero al tabular aunque se vea a la derecha, y en la confirmación el foco pasa primero por "Cancelar".

## Identidad visual (US #10 regla 5, D-014)

Paleta, tipografía e íconos: `referencias/diseno/identidad.md`. Pantallas: `referencias/diseno/mockups/`, sin preguntas frecuentes ni "Abrir en otra pestaña". Lo que no se deduce de ahí:

- **Variables** en `theme/variables.scss` (`--chat-*`), con los `--ion-*` mapeados. No se escriben colores a mano, salvo blanco y sombras.
- **Error:** la primera oración en negrita y el resto normal.
- **Procesando:** burbuja del asistente con tres puntos animados, `role="status"`.
- **Recuperando:** burbujas esqueleto, un anillo que gira, "Recuperando tu conversación…" y "Esto tomará solo unos segundos".
- **Cancelar:** un arco rojo que gira alrededor del botón; con hover, el cuadrado se agranda un poco.
- **Confirmación:** la alerta de Ionic con `cssClass` propio y los botones apilados, el primario arriba.
- **Íconos del encabezado:** sin círculo de fondo en reposo. **Burbujas:** esquinas uniformes de 16 px.
- **Animaciones sutiles (D-011.3)** en botones, campo, ventana y mensajes. Con `prefers-reduced-motion` no hay ninguna.
- Sin modo oscuro.

## Diseño

- **`chat/chat-store.service.ts`** (raíz): única pieza con lógica. Estado con `signal`s (`items`, `phase`, `conversationId`) y acciones para recuperar, enviar, reintentar, cancelar y empezar de nuevo. Tiene que ser con `signal`s: la app no usa `zone.js`.
- **`chat/chat-api.service.ts`**: las llamadas HTTP, sin estado. Tipos en `chat-api.types.ts`.
- **`chat/chat-error.ts`**: función pura con la tabla de errores. **`conversation-storage.service.ts`**: el ID y su vencimiento. **`markdown.ts`**: Markdown a HTML.
- **`chat/assistant-launcher.component.*`**: botón flotante, ventana, avisos, foco e `inert`. **`ChatPage`** y **`MessageComponent`**: la vista.
- **Estilos** en `theme/assistant.scss`, incluido desde `angular.json`, por el presupuesto de 2 kB por componente.
- **Descartado:** `ngx-markdown`, NgRx, `@ionic/storage` y `fetch` con `AbortController`: suman dependencias o código sin beneficio aquí.

## Verificación

`npm run lint`, `npm test` y `npm run build` desde `frontend/`. Las preguntas frecuentes tienen sus tests en `chat-store.faq.spec.ts` y `chat.page.faq.spec.ts`. Los tests cubren la tabla de errores, el vencimiento del ID, cada caso de la API en `ChatStore`, el Markdown y su sanitizado, la vista y el botón flotante. No tienen test propio los casos de minimizar durante un `404` con reenvío ni durante los 6 minutos agotados (misma lógica: aceptado).

Pedro probó en el navegador (2026-12-17) el chat, la recuperación, los errores, el widget, móvil, foco y Escape.

### Sin probar

En el navegador, con el sistema levantado, en escritorio (≥ 1280 px) y móvil (390 × 844), contra el mockup indicado:

1. Página sin conversación → `*-boton-flotante`. El aviso se desvanece a los 5 s, reaparece con hover o Tab, y oculto no se puede clicar.
2. Abrir → `*-vacio`. Escribir → `*-escribiendo`. Enviar → `*-enviando`.
3. Respuesta con negritas y lista → `*-respuesta`. Cancelar → `*-abortada`, y el hover del cuadrado.
4. Con n8n detenido → `*-error`.
5. Recargar con conversación → `*-cargando`. "Nueva conversación" → `*-confirmar`.
6. Pantalla completa → `desktop-expandido-respuesta`: conserva la conversación y el desplazamiento. En móvil no aparece el botón.
7. Minimizar con conversación → `desktop-boton-en-curso` / `mobile-minimizado`.
8. Consultar, minimizar y esperar la respuesta: aviso, punto blanco y anuncio del lector de pantalla.
9. Tab por todos los botones (anillo de foco) y movimiento reducido del sistema (sin animaciones).
10. Preguntas frecuentes (`feature/faq`) → `desktop-expandido-vacio`, `desktop-widget-Afaq` y `mobile-faq`: lista vacía, elegir, chips, "Ver todas", panel lateral, "Preguntar sobre esto" y su referencia.

## Fuera de alcance

- Caso "sin información": `no_info` se muestra como una respuesta normal (D-003).
- Sincronizar la conversación entre pestañas.
