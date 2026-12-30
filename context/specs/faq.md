# Preguntas frecuentes: chat, backoffice y sugerencias

- **Estado:** en curso: etapas 1 (modelo, API y contexto para n8n; workflow publicado) y 2 (backoffice) implementadas y probadas; etapa 3 (chat) implementada, falta probarla en el navegador; backoffice rehecho con panel de posiciones y borrado lógico (D-027), falta probarlo en el navegador; etapa 4 (sugerencias) implementada, falta probarla con el sistema levantado y calibrar el umbral
- **Creada:** 2026-12-18T16:00-03:00 · **Actualizada:** 2026-12-30T22:30-03:00
- **Relacionado:** US #18, #19, #22 · D-016, D-017, D-026, D-027, D-003, D-004.3, D-005, D-009, D-014, D-022 a D-024 · `specs/backend-api-chat.md`, `specs/frontend-chat.md`

## Objetivo

El estudiante ve hasta 6 preguntas frecuentes en el chat, consulta su respuesta al instante y puede seguir preguntando sobre ella. El administrador las gestiona en el backoffice y, con la función activada, recibe propuestas armadas a partir de las consultas reales, que revisa antes de activarlas. Es una **propuesta para el cliente** (no tiene RF en el SRS): se construyó en una rama aparte, sin afectar el MVP, y se integra en `dev` por PR.

## Contexto

- Al escribir la spec no había código de preguntas frecuentes. El frontend viejo (`1ba421c`, `ec590f3`) apuntaba al mock y se borró en D-009: solo sirve de referencia visual.
- **Datos:** `Mensaje` (`autor`, `contenido`, `fecha_hora`, `conversacion_id`) guarda todas las consultas; `SystemConfig` con `get_config`/`set_config` (`core/config_service.py`) guarda la configuración del sistema (la usa la pausa, `system_controller.py`).
- **Esquema:** sin migraciones; `reset-db` hace `drop_all` + `create_all` y siembra datos (`core/database.py`).
- **Agente:** `agent_client.ask_agent(message, session_id)`; la memoria de n8n es `Simple Memory` (en memoria, por `sessionId`, ventana de 6 y hasta 1500 tokens, D-023): **no lee la base de Flask**. Una salvaguarda descarta las respuestas con datos que no salieron de una herramienta (D-022, D-024): ver [Decisiones abiertas](#decisiones-abiertas).
- **Embeddings:** `utils/embeddings.py`, solo con Ollama (`nomic-embed-text`, D-022), que pide un prefijo por rol (`document` o `query`): para comparar consultas entre sí, el mismo en todas. `numpy` venía como transitiva de `qdrant-client`; las sugerencias la importan, así que quedó declarada en `pyproject.toml`.
- **Backoffice:** patrón de `document_controller.py` (blueprint + `login_required` + Jinja + `flash`), barra lateral en `base.html` (`partials/_sidebar.html` no se usa).
- **Mockups:** `desktop-widget-Afaq` (hoja inferior en el widget), `desktop-expandido-*` (panel lateral), `mobile-faq`; chip en `identidad.md`.

## Requisitos y reglas

### Modelo

- `Faq`: `pregunta` (obligatoria, ≤ 200), `respuesta` (obligatoria, Markdown, ≤ 1000: puede viajar como contexto al agente, D-026), `orden` (posición en el chat, 1 a 6, solo en las activas; 0 en las inactivas), `estado` (`PUBLICADA` = activa, `INACTIVA`; `BORRADOR` queda permitido en la restricción por los datos de la etapa 2 y se trata como inactiva), `origen` ∈ {`MANUAL`, `SUGERIDA`}, fechas de creación, actualización y eliminación (D-027).
- **Eliminar es lógico** (`fecha_eliminacion`): la fila queda, porque `faq_consultas` la referencia (y servirá para estadísticas), pero no aparece en el backoffice, el chat ni el panel.
- Máximo **6** activas, una por posición; la API devuelve igual como mucho 6, por orden.

### Chat (US #18)

- **Bienvenida** (D-016.4, revisada el 2026-12-30): sin burbuja de saludo. La conversación vacía muestra "¿En qué puedo ayudarte?" (D-004.3) y la lista; al elegir una pregunta, el hilo empieza con la pregunta del estudiante.
- Conversación vacía: lista; con mensajes: chips + "Ver todas" (hoja inferior en widget y móvil); pantalla completa en escritorio: panel lateral.
- Sin preguntas o con error al obtenerlas: no se muestra la sección; el chat funciona igual.
- **Elegir una pregunta** (cambia la regla 3 de la US #18; D-016.3): se registra en la conversación como un par pregunta/respuesta marcado como pregunta frecuente, sin consultar al modelo. Crea la conversación si no existe. Deshabilitado mientras se procesa una consulta.
- **"Preguntar sobre esto"** (D-026): debajo de la respuesta de una pregunta frecuente. Muestra una referencia encima del campo de texto ("Sobre: ¿…?") con una cruz para quitarla; la consulta siguiente lleva `faq_id` y la referencia desaparece. Flask le pasa a n8n, aparte de `message`, la pregunta y la respuesta tal como se guardaron en la conversación. Sin el botón, la consulta va sin ese contexto. Lo guardado en `Mensaje` es solo el texto del estudiante.

### API pública (se suma a `/api/v1/chat`, mismas reglas de errores y CORS)

- `GET /api/v1/chat/faqs` → `200 {"faqs": [{"id", "question", "answer"}]}` (activas y no eliminadas, por posición, máx. 6).
- `POST /api/v1/chat/faqs/<id>/ask` con `{"conversation_id": uuid | null}` → `200` con la misma forma que el envío de mensajes (`conversation_id` y los dos mensajes). Errores: `404 faq_not_found` (inexistente, inactiva o eliminada), `404 conversation_not_found`, `400` de validación.
- `POST /api/v1/chat/messages` suma `faq_id` opcional, y todos los mensajes, el campo `faq_id` (`null` si no vienen de una pregunta frecuente). Detalle en `backend-api-chat.md`, secciones 1, 2, 5 y 6.

### Backoffice (US #19)

Rehecho a pedido de Pedro el 2026-12-30 (D-027; propuesta en `referencias/diseno/propuestas/faq-backoffice.html`, alternativa B).

- Sección "Preguntas frecuentes" (`/faq/`, en la barra lateral). Dos estados, **Activa** e **Inactiva**, como los botones "Activar" y "Desactivar". Una nueva queda inactiva salvo que se le dé una posición al crearla.
- **Panel "En el chat"** (arriba del listado): 6 casilleros numerados (el 1 primero; en el widget, en una columna en el mismo orden) y debajo las inactivas. Arrastrar una inactiva a un casillero la activa ahí (si estaba ocupado, la anterior queda inactiva); entre casilleros se intercambian; la cruz o soltarla en las inactivas la desactiva. Sin mouse: clic (o Enter) en la pregunta y después en el casillero; Escape cancela. Los cambios se acumulan y se guardan juntos con "Guardar posiciones" (o "Descartar"). Lo dibuja `static/scripts/faq_positions.js` con `faq/_positions.html`.
- **Listado:** casilla por fila y "Seleccionar todas"; con alguna marcada, barra "N seleccionadas" con **Desactivar** y **Eliminar**. Columnas: pregunta, estado, origen y última actualización (sin posición: la muestra el panel). Primero las activas en el orden del chat, después las inactivas, la última tocada arriba. Por fila: Editar, Activar (en la primera posición libre; con las 6 ocupadas, un aviso) o Desactivar, y separado al final Eliminar.
- **Desactivar y Eliminar se distinguen:** Desactivar es gris con el ojo tachado y su modal es neutro ("No se borran"). Eliminar es rojo con papelera; su modal tiene el encabezado rojo, dice "Se eliminan para siempre. No se puede deshacer." y el botón es "Eliminar definitivamente". Ambos listan las preguntas afectadas.
- **Formulario:** pregunta y respuesta, solo "Cancelar" y "Guardar". Al costado, "Vista en el chat": el mismo panel, en una columna, con la pregunta que se edita marcada ("Esta", con el texto que se va escribiendo); ahí se decide si esta u otra ocupa una posición, y se guarda con el formulario.
- Validación en el servidor: se recortan los espacios; pregunta ≤ 200 y respuesta ≤ 1000. Posiciones: valores numéricos de preguntas existentes y no eliminadas, sin repetir. Con un error del formulario responde `400`, no guarda nada (tampoco las posiciones), dice qué falta y conserva lo escrito.
- Si los `orden` guardados no son posiciones válidas y únicas (datos de la etapa 2), el panel las muestra en el orden del chat, y activar o guardar posiciones las renumera.
- Editar una activa cambia el chat apenas se guarda; el formulario lo avisa.
- Las confirmaciones usan un modal de la página, nunca `window.confirm()` ni `<dialog>`; lo mismo en el chat.

### Sugerencias (US #22)

- Interruptor `faq_suggestions_enabled` en `SystemConfig`, desde la página de pausa; visible en el estado del sistema. Desactivado por defecto.
- **A pedido** del administrador, con un rango de fechas: se toman las consultas del estudiante, se filtran y se agrupan por similitud de embeddings. Sin modelo de lenguaje en este paso.
- **Filtros:** fuera las consultas de preguntas frecuentes, las < 10 caracteres, las que tienen patrones de datos personales (correo, DNI, teléfono, legajo) y las que tienen malas palabras (lista en un archivo).
- **Un grupo es frecuente** si reúne ≥ 3 conversaciones distintas (configurable). Se muestra con su cantidad, la consulta más representativa y hasta 5 ejemplos.
- Desde un grupo, el administrador ajusta la pregunta y pide una **respuesta propuesta**: se envía al agente con un `sessionId` nuevo, y el resultado queda como `Faq` inactiva, origen `SUGERIDA`. Si el agente falla: aviso, y se puede escribir a mano.
- Los grupos no se guardan: se recalculan en cada pedido.
- **Cómo quedó** (etapa 4):
  - Página "Sugerencias" (`/faq/suggestions/`, botón en Preguntas frecuentes). Desactivada: lo dice y enlaza a la pausa, sin formulario. Activada: rango "Desde"/"Hasta" (fechas de Argentina, -03:00, ambas incluidas; por defecto los últimos 30 días). Resumen: consultas analizadas y descartadas por motivo.
  - Interruptor en la pausa del sistema (tarjeta propia, `POST /faq/suggestions/settings`) y estado "Activadas"/"Desactivadas" en el estado del sistema.
  - Consultas: mensajes `USUARIO` del rango sin fila en `faq_consultas`, de conversaciones activas o dadas de baja. Datos personales: correo, DNI (7 u 8 dígitos, con o sin puntos), teléfono (con característica, o local como `4555-1234`), legajo `12345/6` o "legajo" con número; antes se quitan las fechas (`15/03/2026`, `2026-03-15`, `15.03.2026`) y los montos con `$`. Ante la duda se descarta: `1.500.000` sin `$` cuenta como DNI. Malas palabras: `core/faq/malas_palabras.txt`, palabras completas sin tildes ni mayúsculas.
  - Agrupado: textos iguales (sin distinguir mayúsculas, tildes ni espacios extra) se embeben una vez; prefijo `clustering: ` de nomic-embed-text; voraz por centroide, empezando por los más repetidos; hasta 2000 textos distintos por pedido (si hay más, se avisa). Representativa: la más repetida y, a igualdad, la más cercana al centro. Umbral `FAQ_SUGGESTION_SIMILARITY` (0.80, entre 0 y 1) y mínimo `FAQ_SUGGESTION_MIN_CONVERSATIONS` (3, al menos 2), por variables de entorno.
  - Respuesta propuesta: a la pregunta (editable, ≤ 200) se le pide al agente una respuesta con `sessionId` nuevo, sin guardar nada en conversaciones. Si llega bien, se crea inactiva y `SUGERIDA` y se abre su edición para revisarla. El pedido lleva `faq_draft: true`: el agente responde solo con los datos, sin preguntas ni ofrecimientos, y sin respuesta verificada devuelve vacío (D-026, revisión). Si el agente falla o no pudo verificar, o la respuesta pasa de 1000 caracteres, se abre el formulario de nueva pregunta con lo que haya y origen `SUGERIDA`, para completarla o acortarla a mano.
  - Descartar una propuesta es eliminarla (D-027).

## Criterios de aceptación

- [x] `GET /faqs` devuelve solo las activas (no eliminadas), por posición y como mucho 6.
- [x] Con 6 activas, el backoffice no activa una séptima (lo dice); en el panel, reemplazar una sí.
- [x] `POST /faqs/<id>/ask` sin conversación crea una y guarda el par marcado; con una conversación dada de baja → `404 conversation_not_found`; con una pregunta inactiva o eliminada → `404 faq_not_found`. No llama a n8n.
- [x] Con "Preguntar sobre esto" (`faq_id`), la consulta llega a n8n con la pregunta y la respuesta guardadas en la conversación; la siguiente sin `faq_id`, no. Un `faq_id` que no se eligió en la conversación → `400` y no se guarda nada.
- [x] En n8n, con `faq`, una respuesta sin herramientas que repite datos de la respuesta oficial queda verificada; una que agrega un dato que no está en ella, no. Sin `faq`, el comportamiento no cambia.
- [ ] En el chat: la lista en vacío, los chips y "Ver todas" con mensajes, el panel en pantalla completa; sin preguntas o con error al obtenerlas, no hay sección y se puede enviar.
- [x] Sin burbuja de saludo: la conversación vacía muestra "¿En qué puedo ayudarte?" y la lista; al recuperar la conversación, el par de la pregunta frecuente aparece en su lugar.
- [x] El backoffice crea, edita, activa, desactiva y elimina (lógico), de a una o varias; ordena en el panel y en el formulario; sin pregunta o respuesta no guarda y dice qué falta; sin sesión redirige al login.
- [x] Con el interruptor apagado no se pueden pedir sugerencias, y el estado del sistema lo muestra.
- [x] Con consultas de prueba (3 conversaciones parecidas, 1 con un correo, 1 desde una pregunta frecuente), se forma un grupo de 3 sin las excluidas; con menos de 3, se informa que no hay grupos. (Con embeddings falsos; con Ollama, sin probar.)
- [x] La respuesta propuesta crea una `SUGERIDA` inactiva y no aparece en el chat hasta activarse; con n8n caído, se ve el aviso. (Con el agente falso; con n8n, sin probar.)

## Diseño

- **Backend:** `core/faq/` (modelo en `faq.py`; filtros y agrupado en `suggestions.py`; el servicio del chat está en `chat_service.py`), `web/controllers/faq_controller.py` (backoffice, con `static/scripts/faq_positions.js`), `web/controllers/faq_suggestion_controller.py` (sugerencias), rutas públicas en `chat_api_controller.py`, contexto para n8n en `chat_service.py`.
- **Marca en el mensaje:** tabla aparte `faq_consultas(mensaje_id, faq_id)`, una fila por cada mensaje del par (con referencia a `mensajes.id`), que `create_all` crea sin tocar las tablas existentes. Alembic queda para después de integrar esta rama (D-017); entonces se podrá pasar a una columna `mensaje.faq_id`.
- **Creación de tablas:** el comando `create-faq-tables` hace `create_all` solo de `faqs` y `faq_consultas` y saltea las que existen, y agrega `faqs.fecha_eliminacion` si falta (`ADD COLUMN IF NOT EXISTS`, D-027); no borra nada ni toca otras tablas. Lo ejecuta Pedro. En una instalación nueva, el reinicio de la base también las crea.
- **Agrupado:** coseno sobre embeddings con un umbral configurable y agrupado voraz en `numpy`. El umbral depende del modelo de embeddings: se calibra con `scripts/calibrar_sugerencias_faq.py`.
- **Frontend:** llamadas en `ChatApiService` y estado en `ChatStore` (lista, elegir, referencia de "Preguntar sobre esto"); lista, chips, hoja y panel en la plantilla de `ChatPage`; marca y botón en `MessageComponent`; estilos en `theme/assistant.scss`.
- **Descartado:** que el modelo lea todas las consultas y escriba las preguntas (no alcanza con un modelo de 3 o 4B, y el texto de los estudiantes entraría al prompt del generador); tarea en segundo plano para generar todo junto (no hay cola: la respuesta se pide por grupo, con un tiempo de espera como el del chat).

## Tareas

- [x] Modelo `Faq` + tabla `faq_consultas`; comando `create-faq-tables`, que crea solo esas dos tablas y no borra nada.
- [x] API pública (`GET /faqs`, `POST /faqs/<id>/ask`, `faq_id` en `/messages`) + contexto para n8n. Tests `pytest`.
- [x] Workflow (D-026), en `chatbot_unlp_v9.3.json` y publicado en n8n (2026-12-29).
- [x] Backoffice: CRUD y barra lateral. Tests de rutas (login, validación, límite de 6).
- [x] Backoffice rehecho (D-027): Activa/Inactiva, panel de posiciones, selección múltiple, borrado lógico. Tests de rutas; prueba en el navegador pendiente.
- [ ] Frontend: lista, chips, "Ver todas", panel, elegir pregunta, "Preguntar sobre esto". Tests Vitest; prueba en el navegador (escritorio y móvil).
- [x] Sugerencias: interruptor (pausa y estado), filtros, agrupado, respuesta propuesta. Tests del filtrado y del agrupado con embeddings falsos. Falta probar con Ollama y n8n, y calibrar el umbral.
- [x] Documentación: `backend-api-chat.md` (endpoints nuevos), `frontend-chat.md`, decisiones, `estado.md`, READMEs (raíz y `backend-flask`), referencias y trazabilidad.

## Fuera de alcance

- Generación periódica con temporizador (iteración siguiente: n8n `Schedule Trigger` → endpoint protegido de Flask).
- Que una pregunta cuente como válida por mencionar una materia: no hay catálogo de materias en el sistema.
- Bloquear datos personales en el campo del chat, y una API de estadísticas.
- Alembic y despliegue unificado (D-017).

## Decisiones abiertas

Ninguna. El contexto de la pregunta frecuente se resolvió el 2026-12-29: a pedido, con un campo aparte y `respaldoFaq` en la salvaguarda (D-026). Que Flask maneje todo el contexto quedó postergado (D-025, US #23).

## Cierre

### Ajuste: respuesta propuesta que está en un documento (2026-12-30)

- **Problema:** con "Tienes información sobre la enseñanza de mátematica en 2025?", el modelo decía que no había información sin buscar, también en el reintento (535 y 536). La salvaguarda lo descartaba y la propuesta quedaba vacía. En el chat pasaba lo mismo (537). El documento estaba cargado y la búsqueda lo encontraba (538 y 539).
- **Cambio, solo en "Preparar reintento":** si la primera respuesta niega datos sin haber buscado y la pregunta es de lo que suele estar en un documento (enseñanza, evaluación, contenidos, bibliografía, "información sobre…"), el reintento pide buscar en los documentos, en la misma pregunta. En la nota interna sola no alcanzaba (540 a 542). No se pide si la pregunta nombra algo de otra herramienta ni si pide ignorar las instrucciones: después de una búsqueda, la salvaguarda da la respuesta por verificada.
- **Resultados:** publicado el 2026-12-30 (igual al archivo) y probado desde el backoffice con esta pregunta (566). Antes, en el borrador, con la versión final: esta pregunta como sugerencia (561) y en el chat (562), C2 (563), H2 (564) y F4 (565), aprobados. Con la versión anterior del pedido, que se agregaba en más casos: la sugerencia 4 de 4 (548 a 550 y 556), el chat (551), F6 (553), F1 (555), D4 (557), H1 (558), A2 (559) y "¿qué bibliografía usa?" después de F1 (560); una pregunta sin documento (becas, 554) responde que no hay información, sin inventar. El resto de los casos generales no se repitió: el cambio solo actúa en el reintento.
- **Fuera de n8n** (Node): 40 de 40 casos, entre ellos los que encontró la revisión.
- **Límite:** una pregunta que está en un documento, pero que no usa ninguna de esas palabras, puede seguir quedando sin propuesta.

### Ajuste: "Preguntar sobre esto" y respuesta propuesta (2026-12-30)

- **Problema:** el modelo ignoraba la pregunta frecuente (ejecuciones 500 a 502), y la propuesta copiaba una indicación interna de la herramienta (499). Cambios en D-026, revisión del punto 3.
- **Workflow, probado en el borrador y publicado el 2026-12-30** (en lo publicado, ejecuciones 531 y 532; igual al archivo, comparado nodo por nodo). Con la versión final: cursadas (527), correlativas (528, con reintento), "¿hasta qué hora?" (529) y propuesta de finales (530). Con la anterior, que solo difiere en la salvaguarda y en el recorte del historial: propuesta de correlativas (519), seguimiento sin el botón (523) y muestra general A2, F1, H2, B1 y E1 (520 a 522, 524 y 525), todos aprobados. Horarios (505) y otra materia (507) aprobaron con una versión anterior del borrador.
- **Fuera de n8n** (Node, con el código del archivo): 76 de 76 casos en los dos nodos de revisión, entre ellos los que encontró la revisión: fecha o aula inventada junto a una hora oficial, otro año, hora oficial aplicada a otra cosa y negar lo que la respuesta oficial afirma; todos rechazados.
- `pytest`: 234 pasan (1 nuevo: `faq_draft` se envía solo al pedirlo). Los dobles de `ask_agent` de `test_faq_suggestions.py` aceptan el parámetro nuevo.
- **No se repitieron los 52 casos:** sin `faq` ni `faq_draft`, el modelo recibe el mismo texto que antes.
- **Límites:** "gracias" con la referencia puesta repite la respuesta oficial (526). Una fecha pasada sin año ("la semana del 17/8") puede salir en futuro. Una propuesta puede decir solo que no hay datos publicados (si el agente consultó y no encontró): el administrador la elimina. `respaldoFaq` rechaza "17 de agosto" si la respuesta oficial dice "17/8".
- **Probado con el sistema levantado (2026-12-30, el usuario):** "Preguntar sobre esto" en el chat y la respuesta propuesta en el backoffice.

### Etapa 4 (2026-12-30)

- `pytest`: 233 pasan (55 nuevos en `tests/test_faq_suggestions.py`, entre ellos el escenario del criterio completo: filtros, agrupado con embeddings falsos, rango de fechas en hora de Argentina, exclusión de las consultas de preguntas frecuentes y del bot, interruptor y estado, página, aviso sin Ollama, escapado, propuesta con el agente falso, agente caído, respuesta demasiado larga, validación y origen).
- **Dependencia:** `numpy` declarada en `pyproject.toml` (ya estaba en `poetry.lock` por `qdrant-client`; el lock solo cambió su hash).
- **Variables nuevas** en `docker-compose.yml`, con valores por defecto: `FAQ_SUGGESTION_SIMILARITY` y `FAQ_SUGGESTION_MIN_CONVERSATIONS`.
- **Umbral sin calibrar:** 0.80 es una estimación. `scripts/calibrar_sugerencias_faq.py` compara pares parecidos y distintos con Ollama y sugiere un valor.
- **Sin probar con el sistema levantado:** embeddings reales, la respuesta del agente (tiempo y contenido, incluido el mensaje de "no pude verificar" de la salvaguarda), la página en el navegador.
- Revisión: el filtro de datos personales ya no descarta fechas ni montos con `$`; fechas fuera de 2000–2999 se rechazan (antes daban `500`); un error de la propuesta vuelve siempre a la página de sugerencias (no al `Referer`); el interruptor avisa si no se pudo guardar; se valida que lleguen tantos embeddings como textos.
- **Límites aceptados:** el pedido de respuesta espera al agente hasta el tiempo del chat (350 s) con la página cargando; los embeddings se piden en lotes de 32 con 120 s cada uno y sin tope global, así que un rango con miles de consultas puede tardar minutos; un grupo ya convertido en pregunta frecuente sigue apareciendo mientras haya consultas en el rango (no se compara con las existentes).

### Backoffice rehecho (D-027, 2026-12-30)

- `pytest`: 178 pasan. `tests/test_faq_backoffice.py` se reescribió para el comportamiento nuevo (62 tests: login en las 9 rutas, estados, panel y sus datos, posiciones válidas e inválidas, activar en la primera libre y con las 6 ocupadas, desactivar y eliminar de a una y varias, eliminada = inexistente, formulario con posiciones, escapado). Dos nuevos en `test_faq_api.py`: `create-faq-tables` agrega la columna a una tabla existente sin perder datos, y la API excluye una eliminada aunque figure activa.
- `faq_positions.js` y el script del listado, probados fuera del navegador (jsdom) sobre las páginas que genera Flask: elegir y reemplazar, mover, sacar, descartar, aviso de cambios, la pregunta que se edita con su texto en vivo, barra de selección y los dos modales con sus campos `ids`.
- **Hay que ejecutar `create-faq-tables` otra vez** en la base de Docker: agrega `fecha_eliminacion`. Sin eso fallan con `500` la sección del backoffice y también `GET /faqs` y `POST /faqs/<id>/ask` (el chat oculta las preguntas frecuentes).
- Revisión: un arrastre cancelado ya no deja una elección pendiente; el foco se conserva al redibujar el panel; casilleros y preguntas son `div role="button"` (Firefox no arrastra `<button>`); desactivar cuenta solo las que estaban activas; un error del formulario conserva lo movido en el panel; el aviso "Está activa" mira si ocupa una posición; la API filtra también `fecha_eliminacion`.
- **Sin probar en el navegador:** arrastrar y soltar real (también en Firefox), foco y teclado, el aspecto del panel en escritorio y en el ancho del formulario.
- **Aceptado:** los cambios del panel sin guardar se pierden al salir de la página sin aviso.
- **Límite aceptado:** dos administradores que guardan posiciones a la vez: gana el último.

### Etapa 3 (2026-12-29)

- `npm run lint`, `npm test` (115 tras quitar la bienvenida; eran 116: 89 anteriores y 27 nuevos en `chat-store.faq.spec.ts` y `chat.page.faq.spec.ts`) y `npm run build` pasan. Los dos tests de vista existentes ahora descartan el pedido de preguntas frecuentes antes de `verify()`; sus aserciones no cambiaron.
- **Bienvenida (decidido por Pedro, 2026-12-30):** se quitó la burbuja de saludo; queda "¿En qué puedo ayudarte?" (D-004.3). `mobile-faq` y `desktop-widget-Afaq` la muestran: en eso no se siguen. Tests: 115.
- Revisión: la hoja deja inerte lo de atrás y devuelve el foco al cerrarse; si la conversación se pierde (D-008.3), los pares viejos dejan de ofrecer "Preguntar sobre esto"; elegir otra pregunta quita la referencia; sin chips sobre una recuperación fallida; `faq_not_found` dice "Esa pregunta frecuente ya no está disponible. Elige otra o escribe tu consulta."
- **Sin probar en el navegador:** ver `frontend-chat.md`, "Sin probar", punto 10.

### Etapa 2 (2026-12-29)

- `pytest`: 150 pasan (36 nuevos en `tests/test_faq_backoffice.py`): login en todas las rutas, validaciones, límite de 6, publicar y desactivar reflejado en `GET /api/v1/chat/faqs`, escapado y saltos de línea (`\r\n` se guarda como `\n`, para que el límite de 1000 coincida con el del navegador).
- Sin CSRF, como el resto del backoffice: deuda anotada en `estado.md` (US #20).
- La barra lateral real está en `base.html`; `partials/_sidebar.html` no se usa.
- **Sin probar en el navegador:** la sección con el sistema levantado.
- **Límite aceptado:** dos administradores que publican a la vez pueden dejar 7 publicadas; la API igual muestra 6. (Reemplazado por D-027: ahora gana el último que guarda posiciones.)

### Etapa 1 (2026-12-29)

- **Backend:** `pytest`, 114 pasan (87 anteriores y 27 nuevos: `tests/test_faq_api.py` y uno en `tests/test_agent_client.py`). El fake de n8n de `tests/test_chat_api.py` ahora acepta `faq` (no cambia ninguna aserción).
- **`respaldoFaq`, fuera de n8n** (Node, con el código del archivo): 16 de 16 casos, entre ellos los de la revisión: fecha inventada con números de la respuesta oficial ("20 de marzo" desde "20 hs"), hora mal combinada, requisito inventado, negación y ofrecimiento con datos oficiales, enlace ajeno, `faq` vacío o de texto, todos rechazados; copia, paráfrasis con tramos oficiales y enlace oficial, aceptados. Límite conocido: datos oficiales recombinados (D-026).
- **Workflow, en el borrador** (ejecuciones manuales 484 a 497, GPU; 484 a 493 con la primera versión de `respaldoFaq`):
  - Con `faq`: dato de la respuesta oficial (484 y 494, la copia casi entera: verificada), "gracias" (485), consulta de otro tema (487: usa la herramienta, como A1) y una pregunta frecuente que dice "según el reglamento" (488: no la descarta; respuesta dudosa, porque deduce "no podrás rendir" y ofrece buscar).
  - Dato que no está en la respuesta oficial (496: "No tengo información sobre la hora…") y paráfrasis que agrega "no hay forma de hacerlo después del plazo" (495): las dos sin respaldo, y el reintento tampoco; el estudiante ve el mensaje de "No pude verificar". Es lo mismo que pasa sin pregunta frecuente cuando el modelo dice que no tiene datos sin consultar.
  - Sin `faq`, una muestra de cada grupo: B1 (también con la versión final, 497), D1, E1 (con reintento, como antes), F1 y H2 (mensaje de alcance). Todos aprobados.
  - **No se repitieron los 52 casos:** sin `faq` las instrucciones son idénticas (la expresión agrega un texto vacío) y `respaldoFaq` devuelve `false`, así que la salvaguarda decide igual que antes.
- **Con el sistema levantado** (2026-12-29, Pedro): tras `create-faq-tables` en la base de Docker, `GET /faqs` devuelve `{"faqs": []}` y `POST /faqs/1/ask` con `{}` responde `faq_not_found`, como se esperaba con la tabla vacía. Que respondan sin error `500` confirma que las tablas existen.
- **Sin probar con el sistema levantado:** elegir una pregunta publicada y "Preguntar sobre esto" de punta a punta. Se prueba con el backoffice (etapa 2) o el chat (etapa 3), cuando se puedan cargar preguntas.
