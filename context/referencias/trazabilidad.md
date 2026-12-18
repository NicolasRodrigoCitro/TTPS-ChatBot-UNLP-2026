# Trazabilidad: historias ↔ RF ↔ mockups

Relaciona cada historia de Taiga (proyecto `TTPS`) con los requisitos del [SRS](SRS.md) y los [mockups](diseno/mockups/) que la ilustran. Si hay conflicto, aplica la precedencia de [README.md](README.md): SRS > historias > mockups.

## Reglas

- De cada historia se copia **solo la ref (`#N`) y el título**, con la fecha de consulta. El contenido y el estado viven en Taiga; este archivo no copia el backlog.
- La fecha es la de la última lectura en Taiga (ISO 8601, `-03:00`). Si al releer la historia cambió el título o el alcance, se actualiza la fila y la fecha.
- Los RF se citan con el formato del SRS (`RF 00`, `RNF 05`). Los mockups, por nombre de archivo sin extensión.
- Una historia sin RF, o un RF sin historia, se anota en "Discrepancias".

## Historias

Proyecto `TTPS` (ID 1814508, slug `nicolasrodrigocitro-ttps`). La capa es la etiqueta de Taiga (D-006). Los cambios propuestos a las historias #2 a #13 están como comentarios en cada una, pendientes de que una persona los aplique.

| Historia | Título | Consultada | Capa | RF / RNF | Mockups | Notas |
|---|---|---|---|---|---|---|
| #1 | Template | 2026-12-17 | — | — | — | Plantilla, no es historia; copiada a la wiki (`plantilla-historia-de-usuario`), falta archivarla (D-006) |
| #2 | Enviar mensaje al chatbot | 2026-12-17 | frontend, backend | RF 00 | `*-escribiendo`, `*-enviando` | Falta validar campo vacío y largo máximo (D-004) |
| #3 | Recibir Mensaje de Respuesta | 2026-12-17 | frontend, backend | RF 00, RF 06 | `*-respuesta`, `*-error` | El escenario 3, "sin información", queda fuera del MVP (D-003) |
| #4 | Iniciar nueva conversación | 2026-12-17 | frontend | RF 04, RF 05 | `*-confirmar`, `*-vacio` | Falta el escenario sin conversación previa (D-004, D-005) |
| #5 | Registrar interacción | 2026-12-17 | backoffice (propuesto: + backend) | RF 07 | — | La guarda el endpoint de chat (D-005); el título lo genera otro integrante |
| #6 | Visualizar conversación | 2026-12-17 | frontend | RF 02 | `*-respuesta`, `desktop-pestana` | Markdown y estado vacío (D-004) |
| #7 | Visualizar procesamiento de solicitud | 2026-12-17 | frontend | RF 03 | `*-cargando`, `*-abortada` | Se bloquea el campo y aparece el botón de cancelar (D-004) |
| #8 | Persistencia de la Conversación en el dispositivo | 2026-12-17 | frontend, backend | RF 01 | `desktop-boton-en-curso`, `mobile-minimizado` | El ID lo genera el servidor; `localStorage` con vencimiento de 24 h (D-005) |
| #9 | Listado de conversación | 2026-12-17 | backoffice | RF 08 | — | Faltan los filtros de RF 08 |
| #10 | Interfaz de Chat | 2026-12-17 | frontend | RNF 01 | `*-boton-flotante`, `desktop-widget-*`, `desktop-expandido-*`, `desktop-pestana`, `mobile-*` | Sin descripción; reúne los modos de widget (D-004) |
| #11 | Acceso a conversación | 2026-12-17 | backoffice | RF 09 | — | Falta marcar la favorita desde el detalle; bug de error 500 en `dev` |
| #12 | Marcado de favorito | 2026-12-17 | backoffice | RF 10, RF 09 | — | Desde el listado y el detalle; se puede unificar con #13 |
| #13 | Desmarcado de favorito | 2026-12-17 | backoffice | RF 11, RF 09 | — | Desde el listado y el detalle; se puede unificar con #12 |
| #14 | Cancelar una consulta en curso | 2026-12-17 | frontend, backend | RF 03 (extensión) | `*-abortada` | Creada por el agente (D-004) |
| #15 | Recuperar la conversación en curso al volver | 2026-12-17 | frontend, backend | RF 01 | `desktop-boton-en-curso`, `mobile-minimizado` | Creada por el agente (D-005) |
| #16 | API de chat para la interfaz conversacional | 2026-12-17 | backend | RF 00, RF 01, RF 06, RF 07 | — | Historia técnica; el contrato va en `context/specs/` (D-005) |
| #17 | Mitigar inyección de prompts y consultas fuera del ámbito de la Facultad | 2026-12-17 | ia, backend | RNF 02 | — | Creada por el agente |
| #18 | Ver y consultar preguntas frecuentes en el chat | 2026-12-17 | frontend, backend | Sin RF | `desktop-widget-Afaq`, `mobile-faq` | Prioridad baja, fuera del MVP (D-003) |
| #19 | Gestionar preguntas frecuentes desde el backoffice | 2026-12-17 | backoffice | Sin RF | — | Prioridad baja, fuera del MVP (D-003) |
| #20 | Credenciales, URLs y endpoints en variables de entorno | 2026-12-17 | infra, backend, frontend | RNF 03 | — | Después del MVP (D-003) |

## RF → mockups (base para completar la tabla anterior)

Asignación propuesta según el nombre y el contenido de cada mockup. Revisarla cuando existan las historias.

| Requisito | Mockups |
|---|---|
| RF 00 — Envío y recepción | `desktop-widget-escribiendo`, `desktop-widget-enviando`, `desktop-widget-respuesta`, `desktop-expandido-respuesta`, `desktop-pestana`, `mobile-escribiendo`, `mobile-enviando`, `mobile-respuesta` |
| RF 01 — Persistencia en el dispositivo | `desktop-boton-en-curso`, `mobile-minimizado` (minimizar conserva la sesión) |
| RF 02 — Visualización cronológica | `desktop-widget-respuesta`, `desktop-expandido-respuesta`, `desktop-pestana`, `mobile-respuesta` |
| RF 03 — Indicador de procesamiento | `desktop-widget-cargando`, `mobile-cargando`, `desktop-widget-abortada`, `mobile-abortada` |
| RF 04 / RF 05 — Nueva conversación / eliminar sesión | `desktop-widget-confirmar`, `mobile-confirmar` |
| RF 06 — Fallos y timeouts | `desktop-widget-error`, `mobile-error` |
| RNF 01 — Interfaz web (widget / modal responsivo) | `desktop-boton-flotante`, `mobile-boton-flotante`, `desktop-widget-vacio`, `desktop-expandido-vacio`, `desktop-pestana`, `mobile-vacio` |
| RNF 05 — Acceso anónimo | Pie "Anónimo · La IA puede cometer errores", presente en todos los mockups de chat |
| Sin RF en el SRS: preguntas frecuentes (US #18, #19) | `desktop-widget-Afaq`, `mobile-faq`, panel lateral en `desktop-pestana` y `desktop-expandido-*` |
| RF 07 a RF 11 — Backoffice | Sin mockups: el backoffice se diseñará en su etapa (ver [identidad.md](diseno/identidad.md), ícono "Favorito") |

## Discrepancias detectadas

| Tema | Fuentes en conflicto | Resolución |
|---|---|---|
| Preguntas frecuentes | Mockups y frontend las tienen; el SRS y las historias no | Fuera del MVP salvo que sobre tiempo; se gestionan desde el backoffice (D-003) |
| Abortar consulta | Mockups y guía visual frente al SRS (RF 03) y la US #7 | Entra en el MVP (D-004) |
| Textos de error | SRS y mockup frente a la US #3 | Se usan los textos de la US #3 (D-004) |
| Ionic 7 / Angular 14+ | SRS (2.4) frente al frontend (Ionic 9 / Angular 22) | Se acepta para el MVP (D-003) |
| Canal WhatsApp | SRS (2) y descripción del proyecto en Taiga | Fuera del desarrollo (D-002) |
| Persistencia de la conversación | RF 01 frente a la US #8 (no tiene escenario de recuperación) | El ID lo genera el servidor y la recuperación es temporal (D-005) |
| Favorita desde el detalle | RF 09 frente a las US #11, #12 y #13 | Se puede desde el listado y desde el detalle (D-003, comentario en Taiga) |
| Filtros del listado | RF 08 frente a la US #9 | Hay que agregarlos a la US #9 (comentario en Taiga) |
