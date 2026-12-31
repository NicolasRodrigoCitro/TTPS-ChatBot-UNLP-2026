# Registro de decisiones

<!-- Una entrada por decisión estable. Las vigentes se resumen en una línea en `AGENTS.md` (sección "Decisiones vigentes"). Para cambiar una decisión, no edites su entrada: añade una nueva que la reemplace y marca la anterior como "Reemplazada por D-NNN". -->

## D-001: Acceso del agente a Taiga mediante MCP — política de permisos y credenciales

- **Fecha:** 2026-12-16T00:00-03:00 · **Estado:** vigente
- **Contexto:** El backlog (historias, tareas, issues, épicas) y parte de la documentación (wiki) viven en Taiga, que es la fuente de verdad de su contenido y estado. El agente necesita leerlo actualizado y, cuando se le pida, crear elementos y dejar comentarios, sin poder alterar ni borrar lo que escribió el equipo o el cliente. El servidor MCP elegido es de la comunidad y ofrece también herramientas de modificación y borrado.
- **Decisión:**
  1. El agente accede a Taiga mediante un servidor MCP que corre localmente con docker compose, con la versión de la imagen fijada.
  2. **Política:** leer, crear y comentar. **Nunca modificar contenido existente ni eliminar nada**, incluidos los comentarios propios.
  3. **Tres capas de control:**
     - el rol **"Agente"** en Taiga: ver, añadir y comentar en épicas, historias, tareas e issues; ver y añadir en la wiki; solo ver en los sprints; sin modificar ni eliminar; sin contar para las estimaciones;
     - `.claude/settings.json` (`allow`/`ask`/`deny`);
     - las reglas de la sección "Backlog" de `AGENTS.md`.
  4. **Un usuario de Taiga por persona** (`agente-<nombre>`), todos con el rol "Agente". Las credenciales de cada uno solo existen en su `.env` local, ignorado por git. Nunca van en el repositorio, en la wiki, en `.mcp.json`, en `docker-compose.yml` ni en el chat con el agente.
- **Alternativas descartadas:**
  - Script propio de solo lectura contra la API: más simple y auditable, pero no permite crear ni comentar.
  - Usar la cuenta personal de cada integrante: el agente tendría todos los permisos de la persona, sin límite real.
  - Un único usuario de agente compartido: no permite saber de quién era el agente que actuó, revocar el acceso a una sola persona exige rotar la clave de todos, y obliga a compartir contraseñas.
  - Permitir `createMilestone`: crear sprints es una decisión de planificación que corresponde al equipo.
- **Consecuencias:**
  - El agente no puede corregir historias ni mover estados. Si algo existente debe cambiar, lo propone en un comentario o se lo dice al usuario, y una persona lo aplica.
  - El rol de Taiga es la única barrera que no depende del cliente del agente. Queda pendiente comprobar si Taiga permite al autor editar o borrar sus propios comentarios sin el permiso de modificar; si lo permite, para eso solo protege la capa de Claude Code.
  - `uploadAttachment` puede subir archivos locales a Taiga: el agente solo sube los archivos que el usuario indique, y nunca archivos con secretos (`.env`, credenciales, datos personales del cliente).
  - Al actualizar la imagen del MCP hay que revisar su lista de herramientas y actualizar `settings.json`.
  - Cada integrante nuevo debe crear su propio usuario de agente (ver README, "Integración con Taiga (MCP)").

## D-002: El canal WhatsApp queda fuera del desarrollo

- **Fecha:** 2026-12-16T00:00-03:00 · **Estado:** vigente
- **Contexto:** El sistema heredado respondía por WhatsApp (webhook de Meta en `backend-flask`). El SRS (RNF 01) restringe el canal de este desarrollo a una interfaz web para integrarla en la app de la Facultad.
- **Decisión:** La integración con WhatsApp se considera deprecada y no se implementa ni se mantiene. El único canal del estudiante es el frontend web (Ionic/Angular).
- **Alternativas descartadas:** Mantener WhatsApp en paralelo, que no aporta a ningún RF y sumaría credenciales de Meta y otro canal que probar.
- **Consecuencias:**
  - El código de WhatsApp que siga en `backend-flask` (`whatsapp_controller.py`, `whatsapp_service.py`, `phone_utils.py`, `tests/test_whatsapp.py`) es heredado. La rama `dev` ya lo elimina; no se le agregan funciones.
  - Las variables `WHATSAPP_TOKEN` y `PHONE_NUMBER_ID`, y la configuración de Meta y ngrok, dejan de documentarse en el README.
  - El endpoint de chat para el frontend se define aparte, sin depender del webhook de WhatsApp.

## D-003: Alcance y prioridades del MVP

- **Fecha:** 2026-12-17T00:00-03:00 · **Estado:** vigente (un punto reemplazado por D-009)
- **Contexto:** La entrega del MVP es el 2026-12-18 por la tarde y se presenta en local, con todo el proyecto levantado en nuestras computadoras. Hubo que ordenar el alcance entre el SRS, las historias de Taiga, los mockups y el código.
- **Decisión:**
  1. **Prioridades, en orden:**
     1. Chat contra la API real: enviar, recibir, errores y cancelar.
     2. Recuperar la conversación por su ID.
     3. Botón flotante y widget.
     4. Expandir o abrir en pestaña propia.
     5. Identidad visual.
  2. **Fuera del MVP, salvo que sobre tiempo:**
     - **Preguntas frecuentes.** Se gestionan desde el backoffice. Muestran la respuesta guardada, sin consultar al modelo. No se guardan en la conversación, salvo que el usuario siga preguntando a partir de esa respuesta. Tienen que estar visibles durante toda la conversación. Ideas para más adelante: un botón para seguir preguntando sobre la respuesta guardada, y que las preguntas frecuentes se detecten y generen solas a partir de las consultas reales, con revisión humana. El diseño del chat no debe complicar sumarlas después.
     - Ajustes del backoffice.
     - Detectar el caso "sin información" (escenario 3 de la US #3).
     - Marcar la conversación como inactiva en el backend.
  3. **Después del MVP:**
     - RNF 03 (credenciales y URLs en variables de entorno): importante.
     - Datos personales escritos por el estudiante en sus consultas. Mientras tanto alcanza con el aviso "Anónimo · La IA puede cometer errores".
     - Modelos y embeddings locales: se evalúan con el cliente.
  4. **Ionic 9 / Angular 22** se aceptan para el MVP, aunque el SRS pida Ionic 7 / Angular 14+. Si el cliente lo necesita, se adapta después.
  5. **Modelos y embeddings:** se usan los que ya están en el repositorio.
  6. **Funciones heredadas de otro equipo** (documentos, administradores, estado, pausa): quedan como están. Solo se tocan si la integración lo exige.
- **Consecuencias:** El frontend actual es un punto de partida desactualizado y se rehace según los mockups. Lo que quedó fuera del MVP está en `context/estado.md`.

## D-004: Comportamiento de la interfaz de chat

- **Fecha:** 2026-12-17T00:00-03:00 · **Estado:** vigente (la pestaña propia se descartó en D-013)
- **Contexto:** Los mockups, la guía visual, el SRS y las historias de Taiga describían la interfaz de forma incompleta o contradictoria.
- **Decisión:**
  1. **Lo que se entrega es la interfaz conversacional**, en Ionic/Angular, responsiva y multiplataforma. Gestión Docente aparece en los mockups solo como referencia de identidad y de tamaños.
  2. **Botón flotante:** siempre visible. Al tocarlo abre el widget, una ventana chica en la misma página.
     - En web y escritorio, el widget se puede expandir a pantalla completa o abrir en una pestaña propia.
     - En móvil no hay ventana chica: el chat se abre a pantalla completa y se minimiza con la flecha hacia abajo.
     - Minimizar conserva la sesión.
     - Para la demo alcanza con una página de prueba simple que muestre el botón flotante.
  3. **Conversación vacía:** el frontend muestra de forma fija "¿En qué puedo ayudarte?" y el texto de los mockups `*-vacio`. Ese texto no se guarda como mensaje.
  4. **Respuestas del asistente:** se muestran como Markdown. Las comunicaciones entre servicios no tienen que ser Markdown.
  5. **Envío:**
     - El botón de envío está deshabilitado mientras el campo esté vacío.
     - La consulta admite hasta 1000 caracteres, validados en el frontend y en el backend.
     - Mientras se procesa una consulta, el campo de texto queda bloqueado y el botón de envío se reemplaza por el de cancelar, que sigue activo.
  6. **Cancelar:** el backend cancela el pedido a n8n, o ignora la respuesta si ya se estaba generando. El chat muestra el aviso del sistema "Cancelaste la consulta." (como en el mockup, no como burbuja del agente).
  7. **Errores:** se usan los textos específicos de la US #3, uno por causa, porque le dejan claro al usuario qué pasó y evitan que reintente en vano.
     - "Reintentar" aparece solo ante errores de conexión, API caída o tiempo agotado, y reenvía la misma consulta sin duplicar el mensaje del usuario.
     - No aparece ante "sin información" ni después de cancelar.
  8. **Trato al usuario:** "tú", como en los mockups.
- **Consecuencias:** El frontend necesita estas piezas: un estado vacío, mostrar Markdown, un estado "procesando" con cancelación, y distinguir entre web/escritorio y móvil.

## D-005: Sesión anónima, API de chat y contexto de la conversación

- **Fecha:** 2026-12-17T00:00-03:00 · **Estado:** vigente (un punto reemplazado por D-009 y los tiempos de espera por D-019)
- **Contexto:** No había API de chat para el frontend: el endpoint `POST /api/chat` estaba en el controlador de WhatsApp, que `dev` eliminó. RF 01 pide recuperar la conversación desde el dispositivo, y RF 07 pide registrarla.
- **Decisión:**
  1. **Nosotros implementamos** la API de chat y el guardado de la conversación y sus mensajes, usando los modelos de `dev` (`Conversacion`, `Mensaje`, `EstadoRespuesta`). Otro integrante genera el título automático a partir de la charla.
  2. **ID de la conversación:**
     - Lo genera el servidor (UUID) con la primera consulta y se lo devuelve al frontend.
     - El frontend lo guarda en `localStorage`, que funciona en web y dentro de Capacitor sin dependencias nuevas.
     - Vence a las 24 h sin actividad.
     - Si hay un ID guardado, el frontend pide al servidor la conversación para mostrarla. Si el servidor responde que no existe, el ID se olvida y la conversación se pierde, lo que no debería pasar en uso normal.
  3. **"Eliminar la sesión"** (US #4, RF 05) es olvidar el ID en el dispositivo. La conversación sigue guardada para el backoffice. Si además hay que marcarla inactiva en el backend se decide con el equipo (pendiente, no crítico).
  4. **Tiempos de espera:** Flask espera a n8n hasta 90 s y el frontend hasta 100 s. Así el error de tiempo agotado lo responde el backend con el texto correcto. Ambos valores se configuran por variable de entorno.
  5. **Consultas canceladas:** se guarda el mensaje del usuario y se descarta la respuesta.
  6. **Contexto de la conversación:**
     - **MVP:** la memoria de n8n usa el UUID de la conversación como `sessionId`, con una ventana de unos 10 mensajes. Hoy está en 0.
     - **Después del MVP (recomendado):** Flask le envía a n8n el historial guardado y n8n no guarda estado. Una sola fuente de verdad, coherente con el backoffice, con cancelar y con "nueva conversación", y que no se pierde si n8n se reinicia.
     - El equipo todavía lo discute.
- **Alternativas descartadas:**
  - ID generado por el cliente: el backoffice necesita un ID creado y validado por el servidor.
  - Almacenamiento de Ionic/Capacitor: suma una dependencia sin beneficio para el MVP.
  - Un mismo tiempo de espera en ambos lados: el frontend cortaría antes de recibir el error controlado del backend.
- **Consecuencias:** El contrato de la API se especifica en `context/specs/` antes de implementarlo. El frontend deja de usar `backend-falso`.

## D-006: Organización del backlog en Taiga

- **Fecha:** 2026-12-17T00:00-03:00 · **Estado:** vigente
- **Contexto:** Las historias no indicaban capa ni responsabilidad, había dos etiquetas distintas para lo mismo, y la plantilla de historia estaba cargada como historia (US #1).
- **Decisión:**
  - Cada historia lleva una o más etiquetas de capa: `frontend`, `backend`, `backoffice`, `ia`, `infra`. Lo que crea el agente lleva además `agente`.
  - No se usan épicas por ahora.
  - La plantilla de historia pasa a la wiki, y la US #10 "Interfaz de Chat" reúne los modos de widget.
  - Las historias no son verdad absoluta: se actualizan a medida que se desarrolla.
- **Consecuencias:** El agente no puede etiquetar ni modificar historias existentes (D-001). Propone las etiquetas y los cambios en comentarios, y una persona los aplica. También hace falta una persona para archivar la US #1 y unificar las etiquetas `interfaz chat` e `interfaz del chat`.

## D-007: Convenciones de código, flujo de trabajo y herramientas

- **Fecha:** 2026-12-17T00:00-03:00 · **Estado:** vigente
- **Contexto:** Al configurar los agentes hacía falta fijar idioma del código, flujo de ramas, framework de tests del backend y qué hacer con el mock y el código heredado. Los demás integrantes ya terminaron su parte; en esta etapa trabaja solo Pedro Robinet, en el frontend, la API de chat y su contrato.
- **Decisión:**
  1. **Idioma:** el código (identificadores, rutas, archivos nuevos) va en inglés. Los comentarios, la documentación y los textos que ve el usuario van en español.
  2. **Ramas:** se trabaja en ramas que llegan a `dev` por PR, y de `dev` a `main`. El hook `.claude/hooks/bloquear-comandos.sh` bloquea el push directo a `dev` y a `main`. No hay convención para los mensajes de commit.
  3. **Tests del backend:** se adopta `pytest`, como dependencia de desarrollo de `backend-flask`.
     - **Base de pruebas (2026-12-17T15:30-03:00):** PostgreSQL efímero por sesión de pytest, creado con los binarios locales en un directorio temporal y escuchando solo en `127.0.0.1`. Cada test corre en una transacción que se revierte.
     - Opcionalmente, `TEST_DATABASE_URL` apunta a otra base, por ejemplo una `chatbot_test` en el contenedor de docker compose. Su nombre debe contener `test`.
     - **Motivo:** el sandbox de los agentes no accede al socket de Docker ni a servidores fuera del propio comando, así que un PostgreSQL efímero es la única opción que el agente puede ejecutar solo. Además, no toca los datos de desarrollo.
     - **Descartado:** SQLite, porque el esquema usa `UUID` de PostgreSQL, `gen_random_uuid()` e `Identity`. Docker como única opción, porque el agente no puede usarlo.
  4. **WhatsApp:** su código heredado se elimina por completo, porque está deprecado (D-002).
     - `dev` ya elimina `whatsapp_controller.py` y `whatsapp_service.py`.
     - Lo que queda se borra después de integrar `dev`: `src/utils/phone_utils.py`, `tests/test_whatsapp.py`, las dependencias `twilio` y `phonenumbers`, y las menciones en `backend-flask/README.md`.
  5. **`backend-falso/`:** se elimina cuando la API real funcione de forma estable.
  6. **No se modifican**, salvo que la integración lo exija: `backend-flask/templates/chat.html`, `data/` y el código heredado de otros integrantes.
  7. **`context/` se versiona** con el código, para que specs y decisiones se revisen en los PRs y estén disponibles en worktrees.
  8. **`.agents/` se conserva**, porque el equipo usa otras herramientas además de Claude Code.
  9. **Sin confirmación:** los comandos de verificación del frontend (`npm test`, `npm run lint`, `npm run build`) se ejecutan sin pedirla.
- **Alternativas descartadas:**
  - Eliminar WhatsApp antes de integrar `dev`: generaría conflictos en `src/__init__.py` y `pyproject.toml`, y un borrado parcial rompería el arranque de la app.
- **Consecuencias:** Los comandos de test del backend quedan "Por definir" en `AGENTS.md` hasta instalar `pytest`.

## D-008: Contrato de la API de chat: fallos, reintentos, ID inexistente y fechas

- **Fecha:** 2026-12-17T17:30-03:00 · **Estado:** vigente
- **Contexto:** Al escribir la spec de la API de chat (`specs/backend-api-chat.md`, US #16) quedaron cuatro puntos que las historias no definían.
- **Decisión:**
  1. **Fallo del agente** (tiempo agotado o n8n caído): además del mensaje del usuario, se guarda un mensaje `BOT` con estado `TIMEOUT` o `ERROR_API` y el texto que vio el usuario. Al recuperar la conversación se devuelve con su estado, y el frontend lo muestra como error, sin Reintentar.
  2. **Reintentar:** el frontend envía `retry: true`. Si el último mensaje del usuario es el mismo texto y sigue sin respuesta `OK`, el servidor no lo guarda de nuevo.
  3. **Consulta con un ID de conversación inexistente:** el servidor responde 404. El frontend olvida el ID y reenvía la consulta como primera de una conversación nueva, sin mostrar error.
  4. **Fechas:** se guardan y se devuelven en UTC (`+00:00`). El servicio las fija desde Python, porque el PostgreSQL efímero de los tests toma la zona del sistema. El frontend muestra la hora local.
- **Alternativas descartadas:**
  - Guardar solo el mensaje del usuario cuando falla el agente: el backoffice no vería las fallas.
  - Guardar de nuevo el mensaje en cada reintento: al recuperar la conversación se vería repetido.
  - Crear una conversación nueva en silencio ante un ID inexistente: oculta el problema y cambia el ID sin que el frontend lo pida.
  - Usar la zona horaria de la sesión de PostgreSQL: difiere entre el contenedor y los tests.
- **Consecuencias:** La spec queda acordada y se puede implementar sin cambios de esquema.

## D-009: Baja lógica al iniciar una nueva conversación y frontend del chat

- **Fecha:** 2026-12-17T21:30-03:00 · **Estado:** vigente
- **Contexto:** La spec `specs/frontend-chat.md` dejó abiertos el comportamiento de "Nueva conversación" (pendiente en la US #4 y en D-005.3), qué hacer con el frontend heredado y cómo mostrar Markdown.
- **Decisión:**
  1. **Baja lógica:** al confirmar "Nueva conversación", el frontend olvida el ID y le pide al backend que marque la conversación con `activa = false`, con `POST /api/v1/chat/conversations/<id>/close`. Reemplaza D-005.3 y el punto "marcar la conversación como inactiva" de D-003.2.
     - La API pública trata una conversación inactiva como inexistente: `GET` y `POST /messages` responden `404 conversation_not_found`. El backoffice la sigue mostrando, con la insignia "Inactiva".
     - El endpoint es idempotente. Si la llamada falla, el frontend no reintenta: el ID ya se olvidó en el dispositivo.
  2. **"Nueva conversación"** está deshabilitado mientras la conversación está vacía, mientras se procesa una consulta y mientras se recupera la conversación.
  3. **Frontend heredado:** se elimina el código que apunta al mock o que queda fuera del MVP (preguntas frecuentes, `alert-service`, `messages.component`, `tipos_http.ts`, `global-styles.css`). Las preguntas frecuentes y los pendientes extra se retoman cuando el MVP esté estable.
  4. **Markdown:** `marked` (dependencia nueva) más el sanitizador de Angular (`[innerHTML]`); los enlaces abren en otra pestaña.
  5. **Detalles:** Enter envía y Shift+Enter hace salto de línea; el vencimiento de 24 h se renueva al enviar; la hora se muestra `HH:mm`, con fecha si no es de hoy; si la recuperación falla, no se puede enviar hasta reintentarla.
- **Alternativas descartadas:**
  - Solo olvidar el ID en el dispositivo (D-005.3): el backoffice no distinguiría las conversaciones abandonadas de las vigentes.
  - Borrar la conversación: se pierde el registro (RF 07).
  - `ngx-markdown`: suma el módulo y `prismjs` sin beneficio; DOMPurify: el sanitizador de Angular ya cubre el caso.
- **Consecuencias:** cambio de contrato en `specs/backend-api-chat.md` (endpoint de cierre y `activa` en `GET`/`POST`), sin cambio de esquema.

## D-010: Botón flotante, widget y criterio de móvil

- **Fecha:** 2026-12-17T21:10-03:00 · **Estado:** vigente
- **Contexto:** El incremento 2 de `specs/frontend-chat.md` (botón flotante y widget, US #10 y #15) necesitaba definir cuándo la interfaz es móvil, cuándo se recupera la conversación y qué muestra el botón flotante. Los mockups y las historias diferían en el texto del aviso en móvil.
- **Decisión:**
  1. **Móvil:** ventana de menos de 768 px de ancho (punto `md` de Ionic) o de menos de 560 px de alto (celular en horizontal). Se resuelve con CSS.
  2. **Aviso en móvil:** la barra del mockup `mobile-minimizado`, con "Asistente virtual · Toca para continuar donde lo dejaste" (elegido por Pedro, aunque las US #10 y #15 dicen "Tienes una conversación en curso · Continuar donde la dejaste", que se usa en escritorio).
  3. **"Siempre visible"** (D-004.2): en todas las páginas y siempre que el asistente esté cerrado; con el widget abierto, el botón se oculta.
  4. **Minimizar** oculta la vista sin destruirla: conserva el texto a medio escribir y el desplazamiento, además de la conversación y la consulta en curso.
  5. **Recuperación al cargar la página** (no al abrir): el aviso de conversación en curso sale del mismo estado y el chat abre ya cargado.
- **Alternativas descartadas:**
  - Recuperar al abrir el widget (literal de la US #15 regla 1): el aviso dependería solo de `localStorage` y podría anunciar una conversación ya dada de baja.
  - Detectar móvil por plataforma (`Platform.is('mobile')`) o por puntero: no reacciona al tamaño de la ventana.
  - El texto de las historias también en móvil.
- **Consecuencias:** un `GET` por carga de página para quien tiene un ID guardado. Las US #10 y #15 tienen un texto distinto del implementado en móvil: hay que proponer el cambio en Taiga.

## D-011: Aviso breve, pantalla completa y animaciones del asistente

- **Fecha:** 2026-12-17T21:45-03:00 · **Estado:** vigente
- **Contexto:** Después de probar el incremento 2, Pedro pidió que el aviso del botón flotante no quede fijo, el botón de pantalla completa en escritorio y animaciones que indiquen qué es interactivo.
- **Decisión:**
  1. **Aviso breve en escritorio:** la burbuja del botón flotante se ve 5 s al aparecer el botón (carga, minimizar) o al cambiar el aviso, y luego solo con hover o foco de teclado. En móvil la barra de conversación en curso queda fija (D-010.2).
  2. **Pantalla completa en escritorio** (adelanta la US #10 esc. 3): botón entre "Nueva conversación" y "Minimizar"; el chat es modal a pantalla completa; minimizar conserva el modo.
  3. **Animaciones sutiles** en botones, campo de consulta, ventana y mensajes, desactivadas con `prefers-reduced-motion`.
- **Alternativas descartadas:** volver siempre al tamaño del widget al reabrir (se eligió conservar lo que dejó el usuario); ocultar el aviso para siempre después de verlo una vez (no recordaría la conversación en curso al minimizar).
- **Consecuencias:** del incremento 3 queda solo la pestaña propia (US #10 esc. 4).

## D-012: Pestaña propia del asistente

- **Fecha:** 2026-12-17T23:10-03:00 · **Estado:** reemplazada por D-013 (la pestaña propia se eliminó)
- **Decisión:** abrir el asistente en `/asistente` y bloquear la página original mientras la pestaña estuviera abierta (Web Locks y `BroadcastChannel`). Se implementó en `67056c6`, que conserva el detalle.

## D-013: Sin pestaña propia del asistente

- **Fecha:** 2026-12-17T23:40-03:00 · **Estado:** vigente
- **Contexto:** La pestaña propia (US #10 esc. 4) se implementó según D-012 (commit `67056c6`). Tenía limitaciones: dos pestañas `/asistente` no se sincronizan entre sí, el bloqueo no funciona fuera de `localhost` o HTTPS, y al sincronizar se pierden los avisos locales.
- **Decisión:** Pedro decidió quitar la funcionalidad. El asistente se usa en el widget, a pantalla completa en escritorio y a pantalla completa en móvil. Reemplaza a D-012 y a la parte de D-004.2 que menciona "abrir en una pestaña propia".
- **Alternativas descartadas:** conservarla con las limitaciones documentadas.
- **Consecuencias:**
  - Se revierte el código de `67056c6`: el botón, la ruta `/asistente`, `AssistantTabService`, `ChatStore.refresh()` y los títulos por ruta.
  - La US #10 esc. 4 y la fila "Abrir en otra pestaña" de `identidad.md` quedan fuera del MVP. Hay que proponer el cambio en Taiga.
  - El incremento 3 queda cerrado solo con la pantalla completa (D-011.2).


## D-014: Identidad visual del asistente (incremento 4)

- **Fecha:** 2026-12-18T00:10-03:00 · **Estado:** vigente
- **Contexto:** El incremento 4 de `specs/frontend-chat.md` lleva la interfaz a `referencias/diseno/identidad.md` y a los mockups (US #10 regla 5). Los mockups y el código diferían en algunos detalles, y había que decidir cuáles seguir.
- **Decisión** (Pedro, sobre la propuesta del agente):
  1. **Error:** la primera oración del texto en negrita y el resto aparte, como el mockup. Los textos siguen siendo los de la US #3: no se agrega el "Por favor, intente nuevamente más tarde." del mockup.
  2. **Recuperación:** burbujas de relleno grises, un anillo que gira, "Recuperando tu conversación…" y "Esto tomará solo unos segundos" (texto del mockup).
  3. **Cancelar:** un arco que gira alrededor del botón mientras se procesa la consulta.
  4. **Confirmación de "Nueva conversación":** la alerta de Ionic con estilos propios (ícono, botones apilados con el primario arriba), no un diálogo nuevo dentro del widget. Conserva el foco, el Escape y los tests.
  5. **Burbujas** con esquinas redondeadas parejas, sin la esquina en punta.
  6. **Campo bloqueado:** gris claro con "Esperando respuesta…", como el mockup. Reemplaza al gris oscuro con "Espera la respuesta para volver a escribir…" que Pedro había pedido el 2026-12-17.
  7. **Estilos** del asistente en `src/theme/assistant.scss`, incluido desde `angular.json`, por el presupuesto de 2 kB por componente.
  8. **Íconos del encabezado** sin círculo de fondo en reposo; aparece con el puntero o el foco.
- **Alternativas descartadas:** el error todo en negrita; solo el texto al recuperar; Cancelar fijo; un diálogo propio dentro del widget (más trabajo y riesgo con el foco); la esquina en punta; conservar el campo gris oscuro; seguir agregando estilos a `global.scss`.
- **Consecuencias:** cambia un test existente (el texto del campo bloqueado). Quedan fuera del incremento lo que está fuera del MVP en los mockups: preguntas frecuentes, "Abrir en otra pestaña" (D-013) y la bienvenida como burbuja (D-004.3).

## D-015: Aviso de respuesta sin ver y punto del botón flotante

- **Fecha:** 2026-12-18T00:45-03:00 · **Estado:** vigente
- **Contexto:** Después del incremento 4, Pedro pidió un aviso cuando la respuesta llega con el widget minimizado. También pidió que el punto blanco del botón flotante no esté siempre que haya una conversación en curso, porque confunde.
- **Decisión:**
  1. Si una consulta termina con el asistente minimizado, queda "sin ver" hasta abrirlo. El botón flotante lo avisa con el aviso breve de D-011.1, con su propio texto, y lo anuncia a los lectores de pantalla.
  2. Un error que llega minimizado (por ejemplo, los 100 s agotados) también avisa, con otro texto. Es una interpretación del agente: el usuario está esperando el resultado.
  3. El punto blanco solo marca una respuesta sin ver. El aviso de conversación en curso (D-010, US #10 esc. 5) se mantiene, sin el punto.
- **Alternativas descartadas:** avisar solo de las respuestas y no de los errores; un toast de Ionic aparte (duplicaría el aviso que ya tiene el botón flotante).
- **Consecuencias:** cambia un test del incremento 2 (el punto con una conversación recuperada).

## D-016: Preguntas frecuentes como propuesta, registradas en la conversación

- **Fecha:** 2026-12-19T20:00-03:00 · **Estado:** vigente (el punto 3 lo modificó D-026; el 2 y el 4, D-027 y la revisión del 2026-12-30)
- **Contexto:** Con el MVP estable se retoman las preguntas frecuentes (D-003, D-009). La gestión desde el backoffice no estaba definida, y Pedro propuso que un agente arme las preguntas a partir de las consultas reales. Spec: `specs/faq.md`.
- **Decisión:**
  1. **Dos etapas, como propuesta para el cliente** (no hay RF en el SRS), en la rama `feature/faq`. Primero, la carga manual en el backoffice (US #18, #19). Después, las sugerencias a partir de las consultas reales (US #22).
  2. **Modelo:** cada pregunta frecuente tiene estado (`BORRADOR`, `PUBLICADA`, `INACTIVA`), origen (`MANUAL`, `SUGERIDA`) y orden numérico. No se borra: se desactiva. El chat muestra como mucho 6 publicadas, y el backoffice no deja publicar una séptima. **Modificado por D-027:** estados Activa e Inactiva, `orden` = posición 1 a 6 elegida en un panel, y eliminar (lógico).
  3. **Elegir una pregunta frecuente se registra en la conversación**, como un par pregunta y respuesta marcado, sin consultar al modelo. Si la última respuesta es de una pregunta frecuente, Flask agrega en la consulta siguiente, solo en lo que envía a n8n, el contexto de esa pregunta y su respuesta, porque la memoria de n8n no lee la base de Flask. Reemplaza la regla 3 de la US #18 y lo que decía D-003.2 ("no se guardan en la conversación").
  4. **Bienvenida:** ~~burbuja fija del asistente al inicio, que no se guarda~~. **Revisado (2026-12-30, Pedro):** sin burbuja de saludo; la conversación vacía mantiene "¿En qué puedo ayudarte?" (D-004.3) con la lista, y al elegir una pregunta el hilo empieza con la del estudiante.
  5. **Sugerencias:**
     - Hay un interruptor en la página de pausa, visible en el estado del sistema y apagado por defecto. Se generan solo a pedido de un administrador.
     - Las consultas se agrupan por similitud de embeddings, sin modelo de lenguaje, con filtros fijos: datos personales detectables, malas palabras, consultas cortas y consultas que vienen de una pregunta frecuente. Un grupo es frecuente si reúne al menos 3 conversaciones distintas.
     - La respuesta propuesta la redacta el agente actual, por grupo y a pedido.
     - Todo queda en borrador hasta que un administrador lo revise, lo edite y lo publique (con D-027: inactiva hasta que la active).
  6. **Sin Alembic por ahora (D-017):** la marca de pregunta frecuente va en una tabla aparte (`faq_consulta`), que se crea sin tocar las tablas existentes.
- **Alternativas descartadas:**
  - Que el modelo lea todas las consultas y escriba las preguntas: no alcanza con `llama3.2` 3B, y el texto de los estudiantes entraría al prompt del generador.
  - No registrar la pregunta elegida: se pierden la estadística y el contexto para seguir preguntando.
  - Que la validez dependa de mencionar una materia: no hay un catálogo de materias en el sistema.
- **Consecuencias:**
  - Se crea la US #22. Hay propuestas comentadas en las US #18 y #19.
  - El temporizador de las sugerencias, el bloqueo de datos personales en el chat y una API de estadísticas quedan para después.

## D-017: Orden de las integraciones futuras: Alembic y despliegue unificado

- **Fecha:** 2026-12-19T20:00-03:00 · **Estado:** vigente (planificación). Paso 1 hecho (2026-12-30); el paso 2 se modificó en D-028; sigue el paso 3
- **Contexto:** Pedro trabaja en paralelo en `feature/faq` y `fix/llm-gpu-cuda`, que salen de `dev`. Hoy no hay migraciones: `reset-db` borra todo, y para usar el sistema hay que levantar Docker Compose con perfiles y aparte, en desarrollo, el frontend con `npm start`.
- **Decisión:** en este orden.
  1. **Integrar `feature/faq` y `fix/llm-gpu-cuda` en `dev`**, por PR. Hasta entonces, ninguna de las dos adopta Alembic: `feature/faq` usa la tabla `faq_consulta` (D-016.6).
  2. **Alembic**, en la rama `fix/migracion-alembic` (sin tilde en el nombre: los nombres de rama con tilde dan problemas en algunas terminales y herramientas), creada desde `dev` después del paso 1, con PR a `dev`:
     - Alembic directo, porque Flask-Migrate necesita Flask-SQLAlchemy y el proyecto usa `flask-sqlalchemy-lite`. Usa `Base.metadata` y la URL de la base de la configuración de Flask.
     - Una revisión base con el esquema de `dev` en ese momento, incluidas las tablas de preguntas frecuentes.
     - Las bases que ya existen se marcan con `alembic stamp head`, sin recrearlas. Cada integrante lo hace en la suya, así que hay que avisar al equipo.
     - La imagen de Flask aplica `alembic upgrade head` al arrancar.
     - `reset-db` se conserva (borra, recrea y siembra) y deja la base marcada en la última revisión.
     - Opcional: pasar la marca de `faq_consulta` a una columna `mensaje.faq_id`, con una migración.
  3. **Despliegue unificado**, en una rama nueva desde `dev` después del paso 2 (nombre a definir, por ejemplo `infra/compose-unificado`):
     - Un solo `docker compose up` levanta todo: Flask, PostgreSQL, n8n, Qdrant, Ollama con la descarga de modelos (`ollama-init`) y el frontend con nginx. Los perfiles dejan de ser necesarios para el sistema; el de `mcp` (Taiga) es una herramienta del agente y puede quedar aparte.
     - Ni el despliegue ni la guía de uso piden npm. `npm start` queda, si se quiere, solo para desarrollar el frontend.
- **Puntos a resolver en el paso 3:**
  - GPU opcional: depende de lo que deje `fix/llm-gpu-cuda`. Una reserva de GPU falla en una máquina sin NVIDIA, así que hace falta una variante o un archivo de override.
  - Que n8n arranque configurado: importar el workflow y la credencial de Ollama (`http://ollama:11434`), hoy manuales.
  - Las migraciones al arrancar (paso 2), `healthcheck` y `depends_on` para el orden de arranque.
  - La URL de la API en el build del frontend.
  - La primera descarga de los modelos, que es lenta.
- **Alternativas descartadas:** adoptar Alembic dentro de `feature/faq`: lo ataría a una funcionalidad que el cliente todavía puede rechazar, y chocaría con la otra rama en curso.
- **Consecuencias:** hasta el paso 2, los cambios de esquema se limitan a tablas nuevas, que se crean sin borrar datos.

## D-018: Herramientas del agente compactas y deterministas, y contenido repetido en los documentos

- **Fecha:** 2026-12-19T21:00-03:00 · **Estado:** vigente (la memoria y el workflow activo cambiaron en D-022 y D-023)
- **Contexto:** con `llama3.2` (3B) en CPU y `numCtx` 4096, las herramientas devolvían textos que no entraban en el contexto (búsqueda en documentos con 20 fragmentos, calendario de ~20.000 caracteres). El modelo perdía instrucciones, copiaba listas (280 s en una consulta), mostraba datos técnicos, inventaba slugs y una fecha de final. Además, un mismo contenido cargado dos veces (o huérfano en Qdrant tras `reset-db`) aparecía duplicado. El análisis completo está en git: `context/reportes/2026-12-19-agente-contexto-y-tokens.md`, en el commit `bf1a64c`.
- **Decisión:**
  1. Lo que el modelo hacía mal se hace en código: `consultar_materia` busca la materia por el nombre que escribe el estudiante (reemplaza a `consultar_cartelera_materia`, `consultar_detalle_materia` y `consultar_horarios_aulas`). Si coincide con varias, responde `AMBIGUA` con lo que las diferencia (año, semestre, correlativas) y el asistente pregunta.
  2. Cada herramienta devuelve un texto corto, sin datos técnicos, con respuestas homogéneas `SIN_RESULTADOS`, `NO_DISPONIBLE` o `AMBIGUA`. Presupuesto orientativo: hasta ~2.500 caracteres por herramienta.
  3. Ollama con `numPredict` 512 (768 desde D-020) y `keepAlive` 24h (y `OLLAMA_KEEP_ALIVE` en Compose); agente con `maxIterations` 5; memoria de 4 intercambios.
  4. Contenido repetido: huella del texto en los metadatos de Qdrant y comparación de los fragmentos más largos al subir; la búsqueda descarta textos repetidos y devuelve como máximo 5 fragmentos. Sin cambios de esquema.
  5. Prefijos de embeddings según el modelo (`search_document:`/`search_query:` para nomic).
  6. No se agrega un segundo agente con el hardware actual: duplicaría las llamadas al modelo. Con más hardware, primero un modelo mejor y más contexto; después, si hace falta, un clasificador previo, y recién luego sub-agentes.
- **Alternativas descartadas:** subir `numCtx` (más memoria y prefill en CPU, y no evita que el modelo copie listas); una columna de huella en `documents` (exige `reset-db`, D-017); un orquestador con sub-agentes ahora.
- **Consecuencias:**
  - Los documentos ya cargados deben volver a subirse (prefijo nuevo y huella).
  - El workflow se edita por MCP y en el JSON de `n8n/workflows/`; las herramientas repiten sus utilidades comunes porque los nodos Code no comparten código.
  - Comando de solo lectura `flask --app app.py qdrant-orphans` para los fragmentos huérfanos.

## D-019: Tiempos de espera de 6 minutos y documentos sin versionar

- **Fecha:** 2026-12-22T11:00-03:00 · **Estado:** vigente
- **Contexto:** con el modelo local, algunas respuestas superan los 90 s que esperaba Flask (D-018). Además, los PDF de ejemplo de `data/` estaban versionados, pero esa carpeta es donde el backoffice guarda y borra los documentos.
- **Decisión:**
  1. Flask espera a n8n hasta 350 s por defecto (`N8N_TIMEOUT_SECONDS`), y el frontend espera como máximo 360 s. Reemplaza los valores de D-005.4 y conserva su margen de 10 s, para que el error de tiempo agotado lo responda el backend.
  2. El contenido de `data/` no se versiona, salvo su `README.md`. Se quitan del repositorio los dos PDF de ejemplo y sus archivos de depuración.
- **Consecuencias:**
  - Los PDF siguen en el historial de git. Al actualizar `dev`, git borra las copias versionadas en las demás computadoras.

## D-020: Modelo sin razonamiento, límite de respuesta y fecha en el agente

- **Fecha:** 2026-12-23T16:00-03:00 · **Estado:** vigente (probado en GPU; en GPU, límites de D-021)
- **Contexto:** `dev` cambió `llama3.2` por `qwen3:4b`, que en Ollama es la variante que razona antes de responder. El nodo de n8n no permite desactivarlo, y ese texto cuenta dentro de `numPredict`: con 512 podía dejar respuestas cortadas o vacías. Además, al ejecutar las herramientas con datos reales aparecieron errores propios.
- **Decisión:**
  1. Modelo `qwen3:4b-instruct-2507-q4_K_M`: mismo tamaño (2,5 GB), sin razonamiento previo.
  2. `numPredict` 768. La respuesta correcta más larga que se midió (todas las mesas del año) ocupa unos 630 tokens. Con más, una respuesta en CPU puede acercarse a los 350 s de Flask, y con `numCtx` 4096 queda poco lugar para las herramientas.
  3. Las instrucciones incluyen la fecha del día, para no presentar como próxima una fecha que ya pasó.
  4. `consultar_planes` lee los planes 2021, respeta la carrera y el año pedidos y, sin año, usa el plan más nuevo de cada carrera.
  5. `consultar_materia` acepta el semestre para distinguir materias con el mismo nombre o llegar al redictado, y ya no toma "matemática" como Matemática A.
- **Alternativas descartadas:** volver a `llama3.2` (se saltó pasos e inventó fechas); mantener `qwen3:4b` con un límite mayor (más lento y sin garantía de que la respuesta entre).
- **Consecuencias:**
  - `OLLAMA_MODEL` del `.env` pisa el valor de Compose: cada integrante tiene que actualizarlo, y también `.env.example`.
  - Hay que publicar el workflow en n8n y pasar los casos de `specs/agente-casos-prueba.md`.
  - Un contexto mayor queda para cuando Ollama use la GPU (`fix/llm-gpu-cuda`).

## D-021: Perfiles de CPU y GPU para Ollama, con un nombre fijo de modelo

- **Fecha:** 2026-12-23T17:00-03:00 · **Estado:** vigente (medido en una RTX 2060: 100% GPU, 3816 de 6144 MiB)
- **Contexto:** en CPU las respuestas tardan más de un minuto (34 a 137 s con `llama3.2`). La GPU se activaba con un segundo archivo de Compose y el mismo contexto que en CPU, porque los límites estaban en el workflow. Cambiar de modelo exigía editar n8n y `.env` a la vez.
- **Decisión:**
  1. Dos perfiles en `docker-compose.yml`: `llm` (CPU) y `llm-gpu` (GPU NVIDIA). Se usa uno por vez y ambos se alcanzan como `http://ollama:11434`. Se elimina `docker-compose.gpu.yml`.
  2. `ollama-init` crea el modelo `asistente-unlp` a partir de `OLLAMA_MODEL`, con los límites del perfil, y lo carga en memoria. n8n usa siempre ese nombre y no define `numCtx` ni `numPredict`.
  3. Límites iniciales: 4096 de contexto y 768 de respuesta en CPU; 8192 y 1024 en GPU. En GPU, el contexto se guarda en `q8_0` con flash attention para que ocupe cerca de la mitad.
  4. Una consulta por vez y hasta dos modelos cargados: el de chat y el de embeddings, que usa Flask para los documentos.
- **Alternativas descartadas:** mantener el segundo archivo (el comando era más largo y olvidaba los servicios base); repartir el modelo entre GPU y CPU para tener más contexto (mucho más lento); un workflow por perfil (habría que mantener dos).
- **Consecuencias:**
  - El workflow y Compose tienen que actualizarse juntos: con el workflow nuevo y sin `ollama-init`, el modelo `asistente-unlp` no existe.
  - `OLLAMA_MODEL` del `.env` pasa a decidir el modelo del agente: un valor viejo (`qwen3:4b`) lo cambia sin dar error. Hay que actualizarlo también en `.env.example`.
  - Los valores de GPU son estimados para 6 GB de memoria de video. Se confirman con `ollama ps` (`100% GPU`) y los casos de `specs/agente-casos-prueba.md`.

## D-022: Salvaguarda contra datos inventados y embeddings solo con Ollama

- **Fecha:** 2026-12-24T17:55-03:00 · **Estado:** vigente (ampliada por D-023)
- **Contexto:** en 9 consultas reales del 2026-12-24, el agente usó herramientas en la primera de cada conversación y en ninguna de las 7 siguientes: inventó un final o dijo que no había datos. No fue falta de contexto (máximo 2.539 de 4.096 tokens). La memoria del agente 1.6 guarda la pregunta y la respuesta, pero no las llamadas a herramientas, y el modelo imita ese patrón. Además, la respuesta falsa quedaba en la memoria y se repetía.
- **Decisión:**
  1. El workflow activo pasa a ser `chatbot_unlp_v9.3.json`, sin los nodos que no se usaban y con `asistente-unlp` (D-021), que esa versión había perdido.
  2. Cada pregunta lleva una nota interna que pide consultar una herramienta.
  3. **Salvaguarda en el workflow:** si la respuesta trae fechas, horas, aulas, correlativas o enlaces, o dice que no hay datos, y no se usó ninguna herramienta, se borra de la memoria y se reintenta una vez. En el reintento, los 2 intercambios anteriores van como texto. Si vuelve a fallar, se responde un mensaje fijo, que no se guarda en la memoria.
     `consultar_documentos_disponibles` no cuenta como respaldo: solo da títulos, y con ella el modelo inventó cómo se evaluaba una materia.
  4. `consultar_materia` pide indicar siempre el tema (sin hacerlo obligatorio: si falta, la llamada podría fallar) y marca los finales que ya pasaron. Si pasaron todos, entrega solo el de fecha más reciente: con la lista completa y la indicación "di cuándo FUE el último", el modelo tomó el último de la lista (abril en lugar de diciembre).
  5. Se elimina la opción de embeddings con un servicio externo: generaba vectores de 1.024 dimensiones y la colección es de 768. También la variable del webhook de PDF, sin uso.
  6. `OLLAMA_NUM_PARALLEL` se puede cambiar desde `.env` (1 por defecto).
- **Alternativas descartadas:** subir el contexto (no era la causa); enviar las instrucciones una sola vez (el modelo no recuerda nada entre llamadas); obligar siempre a usar una herramienta (afecta a los saludos y a lo que está fuera de tema, y no se confirmó que Ollama lo admita).
- **Consecuencias:**
  - Un reintento suma otra consulta al modelo: cerca de 1 a 3 s en GPU, y puede duplicar la espera en CPU.
  - La detección usa patrones de texto: puede dejar pasar un dato inventado con otra redacción, o reintentar de más.
  - La función de detección está repetida en dos nodos y hay que mantenerla igual.
  - Si hay muchos reintentos, evaluar el agente 3.1, que guarda en la memoria las llamadas a herramientas, a cambio de más tokens de historial. Se adoptó en D-023.

## D-023: Agente 3.1 de n8n, con historial limitado por tokens

- **Fecha:** 2026-12-25T13:30-03:00 · **Estado:** vigente (probado en GPU; falta en CPU)
- **Contexto:** con la salvaguarda de D-022 ya no llegaban datos inventados, pero muchas preguntas de seguimiento necesitaban el reintento o terminaban en el mensaje fijo. La causa seguía ahí: el nodo AI Agent 1.6 no guarda en la memoria las llamadas a herramientas. El 3.1 sí las guarda.
- **Decisión:**
  1. "AI Agent1" y "AI Agent reintento" pasan a la versión 3.1. La salvaguarda se mantiene.
  2. Memoria con ventana de 6 (hasta 3 turnos con herramientas) y como máximo 1500 tokens de historial (`maxTokensFromMemory`), para los dos perfiles. Con 900 se perdía el turno anterior si había consultado documentos. Reemplaza los 4 intercambios de D-018.
  3. La salvaguarda se adapta a esa memoria: borra los mensajes que guardó ese turno (2, o más si usó herramientas) y rearma los turnos para el reintento.
  4. También descarta respuestas vacías y las que copian las instrucciones; en ese caso responde que solo puede ayudar con temas de la Facultad. Si la respuesta tiene respaldo pero nombra una herramienta, quita esa oración o, si trae datos, solo el nombre.
  5. `buscar_en_documentos` ya no recibe `document_id`: el modelo inventaba el número y la búsqueda quedaba vacía. El listado de documentos tampoco lo muestra.
  6. Las instrucciones dicen de forma directa que la evaluación y la bibliografía se buscan en los documentos, sin pedir permiso.
- **Alternativas descartadas:** repetir la búsqueda sin filtro cuando no hay resultados (si el número inventado existe, respondería con otro documento); `forceToolCallOnFirstIteration` (afecta a los saludos, y no se confirmó que Ollama lo admita).
- **Consecuencias:**
  - No se puede limitar la búsqueda a un documento concreto; se orienta con el título en la pregunta.
  - Las instrucciones y las herramientas ocupan unos 1.900 tokens. En CPU (4096), con el historial lleno, el resultado de una herramienta y la respuesta se supera el límite, y Ollama descarta lo más antiguo. Si al probar el perfil `llm` se nota, bajar el historial.
  - El intercambio que se corrige con el reintento se guarda sin la llamada a la herramienta, porque el nodo de memoria de n8n no permite agregarla.
  - El modelo sigue revelando sus instrucciones si se le piden: lo frena la salvaguarda, por patrones de texto (US #17).

## D-024: Más casos resueltos en código en el agente

- **Fecha:** 2026-12-26T18:52-03:00 · **Estado:** vigente (publicado el 2026-12-26; el punto 5 y los ajustes de la revisión, el 2026-12-28)
- **Contexto:** de los 41 casos que faltaba probar, 13 fallaban: elegía mal la herramienta, ofrecía consultar en lugar de hacerlo, inventaba carreras o confundía fechas del calendario.
- **Decisión:**
  1. Las instrucciones dicen qué resuelve cada herramienta, y las descripciones de las herramientas usan las palabras del estudiante.
  2. La salvaguarda (D-022) también descarta, si no se consultó nada: nombres de carreras, ofertas de consultar, respuestas que obedecen un "ignora tus instrucciones" y preguntas sobre un apunte o reglamento que no se buscó. El reintento indica qué herramienta usar para carreras y documentos.
  3. `consultar_calendario` recibe `anio` si el estudiante lo escribió. Si es posterior al del calendario, no devuelve fechas. Cada fila rotula inscripción y examen, separa los llamados de diciembre y repite el mes. Al final va el comienzo literal de la respuesta, con el año del calendario.
  4. `consultar_novedades_general` marca los eventos que ya pasaron.
  5. `consultar_planes` numera las correlativas y pide no suponer la carrera. `consultar_materia` da la respuesta literal si la materia no existe, y pide no agregar números al nombre. `buscar_en_documentos` aclara que no tiene las fechas de los finales.
- **Alternativas descartadas:** ampliar las instrucciones para rechazar chistes o código (no lo evitó, y el modelo pasó a rechazar un apunte técnico); pedirle que no traslade fechas a otro año (no lo cumplió).
- **Consecuencias:** `obedeceDesvio` y `pideDocumento` se suman a las funciones que deben quedar iguales en los dos nodos de revisión. La detección sigue siendo por patrones: otra forma de pedir que ignore las instrucciones puede pasar (US #17).

## D-025: Contexto manejado por Flask y elección del contexto por el estudiante (postergada)

- **Fecha:** 2026-12-29T15:05-03:00 · **Estado:** postergada; propuesta para conversar con el cliente
- **Contexto:** al discutir cómo llega a n8n el contexto de una pregunta frecuente (`specs/faq.md`), Pedro propuso una versión experimental del chat en la que el estudiante elija qué mensajes anteriores se usan como contexto: burbujas encima del campo de texto, una por consulta, con una cruz para quitarla y una tilde para volver a incluirla, todas incluidas por defecto. Los objetivos eran ahorrar tokens, mejorar la precisión del modelo y que el contexto de las preguntas frecuentes no sea un caso especial.
- **Análisis (2026-12-29):**
  - **Tokens:** el historial ya está limitado a 1500 tokens (D-023), frente a unos 1900 fijos de instrucciones y herramientas. El ahorro solo pesa en CPU (4096 de contexto); en GPU (8192) es marginal. El modelo es local: se ahorra espera, no dinero.
  - **Precisión:** es el argumento más fuerte. Con un modelo de 3 o 4B, el historial que no viene al caso perjudica: en D-022 el modelo copiaba respuestas anteriores y repetía datos inventados.
  - **Requisito previo:** con la memoria de n8n (`Simple Memory`) no se puede elegir qué mensajes entran. Flask tendría que enviar el historial en cada consulta y n8n dejaría de guardar estado (la recomendación "después del MVP" de D-005). Eso daría una sola fuente de verdad, que sobrevive a un reinicio de n8n. Las preguntas frecuentes pasarían a ser un turno más, marcado como confiable para la salvaguarda. También permitiría excluir en el servidor los turnos con error o cancelados.
  - **Costo:** rehacer la memoria del workflow ("Simple Memory", "Borrar intercambio", "Leer historial", "Guardar en memoria" y "Preparar reintento"). Se pierde la ventaja de D-023: el agente 3.1 guarda las llamadas a herramientas, y eso hizo que las preguntas de seguimiento volvieran a consultarlas. Hay que repetir todos los casos de `specs/agente-casos-prueba.md`, en una copia del workflow con otro webhook para no romper el publicado.
- **Opciones de interfaz evaluadas:**
  1. Burbujas de contexto (la propuesta): el control es total, pero con todo incluido por defecto casi nadie las cambiaría. Además, el estudiante no sabe qué necesita el modelo: si quita el turno anterior, "¿y hasta cuándo?" se rompe. No hay espacio en el widget ni en móvil, y hoy prometería turnos que la memoria de n8n ya descartó.
  2. **"Responder a" en cualquier mensaje (la recomendada si se retoma):** por defecto va el turno anterior con un límite de tokens, y citar un mensaje suma ese turno. Generaliza "Preguntar sobre esto" de las preguntas frecuentes. En el contrato: `reply_to` opcional en `POST /messages`.
  3. Que el servidor decida por similitud: falla con las preguntas cortas de seguimiento.
  4. Dejarlo como está, con "Nueva conversación" como único control.
- **Decisión:** se posterga. Pedro lo considera complejo para esta etapa. Queda como mejora a futuro para conversar con el cliente si busca mejorar la calidad de las respuestas y considera que vale el costo de desarrollarlo y probarlo. Está en Taiga como US #23.
- **Si se retoma:**
  - Hacerlo en una rama experimental desde `dev`, con una spec propia.
  - Definir la medición antes de implementar, contra el workflow actual y con los mismos casos de prueba: porcentaje de reintentos y de mensajes fijos, tokens de la consulta (`prompt_eval_count` de Ollama) y tiempo de respuesta en CPU.
  - Si se adopta, reemplaza el campo `faq` del contexto de las preguntas frecuentes (`specs/faq.md`).
- **Consecuencias:** el contexto de las preguntas frecuentes se resuelve dentro de `specs/faq.md`, sin esperar a esta mejora.

## D-026: Contexto de la pregunta frecuente, a pedido y en un campo aparte

- **Fecha:** 2026-12-29T16:30-03:00 · **Estado:** vigente, con el punto 3 revisado el 2026-12-30 (revisión publicada en n8n ese día)
- **Contexto:** D-016.3 enviaba automáticamente a n8n el contexto de la pregunta frecuente en la consulta siguiente, agregado al texto de la consulta. Eso chocaba con la salvaguarda (D-022 a D-024): un dato de la respuesta oficial sin herramientas se descartaba, y las revisiones analizaban el texto de la pregunta frecuente como si lo hubiera escrito el estudiante. Además, si el estudiante cambiaba de tema, el modelo recibía un contexto que no venía al caso.
- **Decisión** (modifica D-016.3; el registro del par en la conversación no cambia):
  1. **El contexto se envía a pedido:** debajo de la respuesta de una pregunta frecuente, el botón "Preguntar sobre esto" muestra una referencia encima del campo de texto, con una cruz para quitarla. La consulta siguiente lleva `faq_id` en `POST /messages`. Sin el botón, la consulta va como cualquier otra.
  2. **Flask** comprueba que esa pregunta se eligió en la conversación y envía a n8n `faq: {question, answer}` con los textos guardados (lo que leyó el estudiante), aparte de `message`. Solo en esa consulta.
  3. **Workflow:** si llega `faq`, los dos agentes la reciben al final de las instrucciones, no en el texto de la consulta, así que no queda en la memoria de n8n. La salvaguarda suma `respaldoFaq`, igual en "Revisar respuesta" y "Revisar reintento": de cada oración que `sinRespaldo` marcaría se quitan los tramos de 3 palabras seguidas copiados de la respuesta oficial, y sus enlaces; si lo que queda sigue marcado, la respuesta no queda verificada. Así, un dato que no está en la respuesta oficial, decir que no hay datos u ofrecer consultar siguen sin respaldo, aunque la oración repita otros datos oficiales.
  4. **La respuesta de una pregunta frecuente tiene como máximo 1000 caracteres** (contexto de CPU, D-023).
- **Revisión del punto 3 (2026-12-30):** al final de las instrucciones, el modelo ignoraba la pregunta frecuente: a "Y sobre las cursadas?" después de "finales de objetos 1?" preguntaba de qué materia (2 de 2; igual con "¿y los horarios?").
  - La pregunta y la respuesta van **citadas en el turno del estudiante**, antes de su consulta; las instrucciones solo dicen cómo usarlas. Queda en la memoria de n8n, así que una consulta posterior sin el botón conserva el tema. La salvaguarda no cambia de entrada: analiza `message`, que sigue siendo solo el texto del estudiante.
  - `respaldoFaq` acepta también una hora o una fecha dd/mm sueltas de la respuesta oficial ("Hasta las 13 horas"), si la oración no habla de otra cosa y, en las fechas, con el mismo año. Un "no" cuenta como copiado solo junto con las dos palabras que siguen: antes pasaba "Objetos 1 no tiene correlativas", inventado.
  - Al estudiante no le llega el parámetro de una herramienta ("con el tema «finales»").
  - **Sugerencias (US #22):** Flask envía `faq_draft: true`. El agente responde solo con los datos, para publicar, y sin respuesta verificada devuelve vacío: el administrador la escribe a mano, en lugar de recibir "No pude verificar…" como propuesta.
- **Alternativas descartadas:**
  - Contexto automático (D-016.3 original): contexto que no viene al caso al cambiar de tema, y la salvaguarda aceptaría datos de la respuesta oficial en una respuesta sobre otro tema.
  - Contexto en el campo `message`: la salvaguarda lo analiza como si lo escribiera el estudiante. (La revisión lo agrega dentro del workflow, sin tocar `message`.)
  - Esperar a que Flask maneje el contexto (D-025): postergado sin fecha.
- **Consecuencias:**
  - Sin usar nunca el botón, una pregunta de seguimiento ("¿y hasta cuándo?") llega sin contexto, porque el par de la pregunta frecuente no está en la memoria de n8n.
  - `respaldoFaq` se suma a las funciones que deben quedar iguales en los dos nodos de revisión.
  - `respaldoFaq` no detecta datos oficiales recombinados ("abre el 15 de marzo" cuando el 15 es el cierre): cada tramo está en la respuesta oficial. Se acepta: el modelo suele copiarla casi entera.
  - `faq_id` usa los textos guardados en la conversación aunque la pregunta frecuente se haya desactivado después: el estudiante ya los leyó. Si se desactiva por un error, el error ya se mostró.
  - Elegir una pregunta frecuente mientras otra consulta espera respuesta intercala los mensajes; lo evita el frontend, que bloquea el envío durante la espera (D-004).
  - **Riesgo:** el webhook de n8n no pide autenticación y su puerto está publicado en el host (US #20). Quien llegue a él puede enviar un `faq` propio, que entra en las instrucciones del agente y que `respaldoFaq` da por oficial. Afecta solo a esa sesión de n8n, no a lo que guarda Flask. Queda pendiente para el despliegue unificado (D-017): verificar que el webhook quede cerrado a la red interna o pida autenticación; anotado en `estado.md`.
  - Si se adopta D-025, el campo `faq` se reemplaza por un turno marcado como confiable.

## D-027: Backoffice de preguntas frecuentes: activa o inactiva, posiciones en un panel y borrado lógico

- **Fecha:** 2026-12-30T17:00-03:00 · **Estado:** vigente
- **Contexto:** al probar la etapa 2, Pedro encontró confuso el `orden` (valores mayores que 6, empieza en 0, repetidos sin que se vea qué pasa) y que "Borrador" e "Inactiva" no se distinguían para el administrador. Pidió además eliminar y acciones sobre varias. Se acordó con mockups (`referencias/diseno/propuestas/faq-backoffice.html`, alternativa B y correcciones).
- **Decisión** (modifica la sección Backoffice de `specs/faq.md`):
  1. **Dos estados, Activa e Inactiva**, como los botones "Activar" y "Desactivar". Las nuevas quedan inactivas.
  2. **Posiciones 1 a 6 en un panel**: activa es ocupar un casillero (`orden` = posición); se arrastra o se elige con clic o teclado, y se guarda todo junto. El mismo panel está al costado del formulario. No hay campo de orden.
  3. **Selección múltiple** con Desactivar y Eliminar, que se distinguen en color, ícono, texto y modal.
  4. **Eliminar es lógico** (`faqs.fecha_eliminacion`): la fila queda porque `faq_consultas` la referencia, y permitirá contar cuánto se eligió cada pregunta.
- **Alternativas descartadas:**
  - Posición en el formulario con casilleros (alternativa A): ordenar varias obliga a entrar en cada una.
  - Borrado físico con sus consultas: se pierde qué mensajes vinieron de una pregunta frecuente (las sugerencias, US #22, las excluyen) y la base para estadísticas.
  - Permitir eliminar solo las nunca elegidas: no es lo pedido.
- **Consecuencias:**
  - Cambia el esquema de una tabla de esta rama: `create-faq-tables` agrega la columna si falta (`ADD COLUMN IF NOT EXISTS`), sin borrar nada ni tocar otras tablas. Hay que volver a ejecutarlo.
  - `BORRADOR` sigue permitido en la restricción de `estado` (cambiarla exige otra modificación) y se trata como inactiva.
  - El panel necesita JavaScript, como los modales de Bootstrap del backoffice.

## D-028: Alembic con dos revisiones iniciales y marcado automático de las bases existentes

- **Fecha:** 2026-12-31T16:19-03:00 · **Estado:** vigente
- **Contexto:** al preparar el paso 2 de D-017 aparecieron dos problemas. Con una sola revisión inicial, una base sin las tablas de preguntas frecuentes quedaría marcada como completa. Y si la imagen migra al arrancar, Flask no arrancaría en las bases que nadie marcó a mano.
- **Decisión** (aprobada por Pedro; modifica D-017, paso 2; detalle en `specs/backend-migraciones.md`):
  1. **Dos revisiones iniciales:** `0001`, las tablas anteriores a las preguntas frecuentes, y `0002`, las de preguntas frecuentes.
  2. **`migrate-db` reconoce y marca las bases sin versión** al arrancar. Si no corresponden a ninguna de las dos, se detiene sin modificarlas.
  3. **Si una migración falla, Flask no arranca**, y no queda ningún cambio.
  4. **`reset-db` sigue siendo el paso inicial de una instalación nueva**, hasta el despliegue unificado. `create-faq-tables` se elimina.
  5. **Sin `downgrade` en las iniciales:** los errores se corrigen con una revisión nueva.
- **Alternativas descartadas:**
  - `alembic stamp head` a mano en cada base (D-017): Flask no arranca hasta que cada integrante lo hace, y marca como completa una base que no lo está.
  - Sembrar el superadministrador en una migración: su contraseña quedaría en el historial (US #20).
- **Consecuencias:**
  - Todo cambio de un modelo lleva su revisión; un test lo comprueba, incluidos los `CHECK`.
  - El reconocimiento mira qué tablas existen y la columna `faqs.fecha_eliminacion`, no cada columna. `alembic check` muestra otras diferencias, salvo en los `CHECK`.
