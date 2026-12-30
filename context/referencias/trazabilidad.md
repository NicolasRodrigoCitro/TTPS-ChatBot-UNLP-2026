# Trazabilidad: historias ↔ RF ↔ mockups

Relaciona cada historia de Taiga (proyecto `TTPS`) con los requisitos del [SRS](SRS.md) y los [mockups](diseno/mockups/) que la ilustran. Si hay conflicto, aplica la precedencia de [README.md](README.md): SRS > historias > mockups.

## Reglas

- De cada historia se copia **solo la ref (`#N`) y el título**, con la fecha de consulta. El contenido y el estado viven en Taiga; este archivo no copia el backlog.
- La fecha es la de la última lectura en Taiga (ISO 8601, `-03:00`). Si al releer la historia cambió el título o el alcance, se actualiza la fila y la fecha.
- Los RF se citan con el formato del SRS (`RF 00`, `RNF 05`). Los mockups, por nombre de archivo sin extensión.
- Una historia sin RF, o un RF sin historia, se anota en "Discrepancias".

## Historias

Proyecto `TTPS` (ID 1814508, slug `nicolasrodrigocitro-ttps`). La capa es la etiqueta de Taiga (D-006). Las #1 y #12 ya no figuran en el backlog, y la #21 es un issue. Los cambios que falta aplicar en Taiga están en [estado.md](../estado.md).

| Historia | Título | Consultada | Capa | RF / RNF | Mockups | Notas |
|---|---|---|---|---|---|---|
| #2 | Enviar mensaje al chatbot | 2026-12-25 | frontend, backend | RF 00 | `*-escribiendo`, `*-enviando` | Incluye campo vacío y máximo de 1000 caracteres (D-004) |
| #3 | Recibir Mensaje de Respuesta | 2026-12-17 | frontend, backend | RF 00, RF 06 | `*-respuesta`, `*-error` | El escenario 3, "sin información", queda fuera del MVP (D-003) |
| #4 | Iniciar nueva conversación | 2026-12-25 | frontend | RF 04, RF 05 | `*-confirmar`, `*-vacio` | Incluye el caso sin conversación previa y la baja lógica (D-009) |
| #5 | Registrar interacción | 2026-12-17 | backoffice (propuesto: + backend) | RF 07 | — | La guarda el endpoint de chat (D-005); el título lo genera otro integrante |
| #6 | Visualizar conversación | 2026-12-17 | frontend | RF 02 | `*-respuesta`, `desktop-pestana` | Markdown y estado vacío (D-004) |
| #7 | Visualizar procesamiento de solicitud | 2026-12-17 | frontend | RF 03 | `*-cargando`, `*-abortada` | Se bloquea el campo y aparece el botón de cancelar (D-004) |
| #8 | Persistencia de la Conversación en el dispositivo | 2026-12-17 | frontend, backend | RF 01 | `desktop-boton-en-curso`, `mobile-minimizado` | El ID lo genera el servidor; `localStorage` con vencimiento de 24 h (D-005) |
| #9 | Listado de conversación | 2026-12-25 | backoffice | RF 08 | — | Ya incluye los filtros de RF 08 |
| #10 | Interfaz de Chat | 2026-12-25 | frontend | RNF 01 | `*-boton-flotante`, `desktop-widget-*`, `desktop-expandido-*`, `mobile-*` | Falta quitar la pestaña propia, descartada en D-013 |
| #11 | Acceso a conversación | 2026-12-25 | backoffice | RF 09 | — | Sin implementar: favorita desde el detalle y conversación inexistente (error 500) |
| #13 | Alternar favorita de una conversación | 2026-12-25 | backoffice | RF 09, RF 10, RF 11 | — | Marcar y desmarcar, desde el listado y el detalle; reúne la antigua #12 |
| #14 | Cancelar una consulta en curso | 2026-12-17 | frontend, backend | RF 03 (extensión) | `*-abortada` | Creada por el agente (D-004) |
| #15 | Recuperar la conversación en curso al volver | 2026-12-17 | frontend, backend | RF 01 | `desktop-boton-en-curso`, `mobile-minimizado` | Creada por el agente (D-005) |
| #16 | API de chat para la interfaz conversacional | 2026-12-17 | backend | RF 00, RF 01, RF 06, RF 07 | — | Historia técnica; el contrato va en `context/specs/` (D-005) |
| #17 | Mitigar inyección de prompts y consultas fuera del ámbito de la Facultad | 2026-12-28 | ia, backend | RNF 02 | — | Creada por el agente. Escenarios 1 a 3: casos H1 a H3 del agente. El 4 (instrucciones en un documento) no tiene caso |
| #18 | Ver y consultar preguntas frecuentes en el chat | 2026-12-29 | frontend, backend | Sin RF | `desktop-widget-Afaq`, `mobile-faq` | Primera etapa de D-016, que cambia las reglas 3 y 4 (comentario en Taiga) |
| #19 | Gestionar preguntas frecuentes desde el backoffice | 2026-12-29 | backoffice | Sin RF | — | Primera etapa de D-016 (comentario en Taiga). D-027 la cambia: Activa/Inactiva, posiciones 1 a 6 en un panel, selección múltiple y borrado lógico (comentario en Taiga, 2026-12-30) |
| #20 | Credenciales, URLs y endpoints en variables de entorno | 2026-12-17 | infra, backend, frontend | RNF 03 | — | Después del MVP (D-003) |
| #22 | Proponer preguntas frecuentes a partir de las consultas reales | 2026-12-29 | backoffice, backend, ia | Sin RF | — | Segunda etapa de D-016. Con D-027, "borrador" y "publicar" pasan a "inactiva" y "activar" (comentario en Taiga, 2026-12-30) |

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
| Preguntas frecuentes | Los mockups las tienen; el SRS no | Fuera del MVP; propuesta para el cliente, implementada (D-016) |
| Abortar consulta | Mockups y guía visual frente al SRS (RF 03) y la US #7 | Entra en el MVP (D-004) |
| Textos de error | SRS y mockup frente a la US #3 | Se usan los textos de la US #3 (D-004) |
| Ionic 7 / Angular 14+ | SRS (2.4) frente al frontend (Ionic 9 / Angular 22) | Se acepta para el MVP (D-003) |
| Canal WhatsApp | SRS (2) y descripción del proyecto en Taiga | Fuera del desarrollo (D-002) |
| Persistencia de la conversación | RF 01 frente a la US #8 (no tiene escenario de recuperación) | El ID lo genera el servidor y la recuperación es temporal (D-005) |
| Favorita desde el detalle | RF 09 frente a las US #11 y #13 | Se puede desde el listado y desde el detalle (D-003, comentario en Taiga) |
| Filtros del listado | RF 08 frente a la US #9 | Agregados a la US #9 |
