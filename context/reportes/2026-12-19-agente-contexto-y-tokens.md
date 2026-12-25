# Agente de n8n: contexto, tokens, tiempos y calidad de respuesta

- **Fecha:** 2026-12-19T21:00-03:00
- **Alcance:** workflow `n8n/workflows/chatbot_unlp_v9.2.json` (en n8n: "Ingesta Universal PDFs - Optimizado"), búsqueda en documentos de `backend-flask` y servicio `ollama` de `docker-compose.yml`.
- **Fuentes:** ejecuciones 25 a 39 de n8n del 2026-12-18 (leídas por MCP), código del repositorio y pruebas de las APIs de la Facultad (`gestiondocente` y `gestionapp`).
- **Decisión asociada:** D-018 en `context/decisiones.md`.

## 1. Resumen

- La demora no está en las APIs ni en Qdrant (una búsqueda tarda unos 3 s): está en lo que **genera** el modelo. En CPU, `llama3.2` (3B) escribe unos 4 tokens por segundo, así que una respuesta de 1.000 tokens tarda más de 4 minutos.
- El contexto del modelo es chico (`numCtx` 4096 tokens) y la parte fija (instrucciones y descripción de las herramientas) ya ocupaba unos 1.800. Las herramientas devolvían textos de hasta 20.000 caracteres, que no entraban. Ollama recorta la entrada sin avisar, y el modelo pierde parte de las instrucciones.
- Con poco contexto y un modelo chico aparecen los tres síntomas vistos: **respuestas lentas** (copia listas enteras), **datos técnicos al estudiante** (porcentajes, chunks) y **datos inventados** (una fecha de final que no existía).
- Los cambios aplicados atacan la causa: herramientas que devuelven poco y limpio, y que hacen en código lo que el modelo hacía mal (buscar el nombre exacto de una materia).

## 2. Cómo se procesa una consulta

1. Flask envía `{message, sessionId}` al webhook de n8n y espera hasta `N8N_TIMEOUT_SECONDS`.
2. El nodo AI Agent arma el mensaje para el modelo: instrucciones (`systemMessage`), la descripción y el esquema de **todas** las herramientas, el historial de la sesión (Simple Memory) y la pregunta.
3. **Primera llamada al modelo:** decide qué herramienta usar.
4. n8n ejecuta la herramienta y agrega su respuesta al mensaje.
5. **Segunda llamada al modelo:** con todo lo anterior más la respuesta de la herramienta, escribe la respuesta (o pide otra herramienta, y se repite).

Cada vuelta vuelve a enviar todo el mensaje. El tiempo de cada llamada tiene dos partes:

- **Lectura de la entrada (prefill):** proporcional a los tokens de entrada. Medido: unos 1.800 tokens en 7 s con el modelo cargado (≈ 250 tokens/s).
- **Generación:** proporcional a los tokens de salida, y mucho más lenta: ≈ 4 tokens/s.

## 3. Lo que muestran las ejecuciones

| Ejecución | Consulta | Duración | Qué pasó |
|---|---|---|---|
| 37 | "objetos?" | 74 s | La primera llamada tardó **57 s** con 1.758 tokens de entrada: el modelo estaba descargado de memoria (en caliente, la misma llamada tarda 7 a 20 s). Llamó a `consultar_materias` **sin texto de búsqueda** y recibió las 20 primeras materias del abecedario, ninguna de Objetos. |
| 33 | "finales de objetos?" | 69 s | No llamó a `consultar_materias`: **inventó el slug** `objetos`. La API respondió 404, pero la herramienta lo informó como "no disponible" (el chequeo `error.response?.status` no funciona con el helper de n8n), y el modelo respondió "intenta más tarde". |
| 34 | "finales de objetos 1?" | 31 s | Volvió a inventar el slug (esta vez acertó). La cartelera no tenía fechas de finales y el modelo **inventó** "viernes 15 de diciembre de 2023, 10:00, aula 3". |
| 35 | "¿enseñanza de matemática en 2025?" (en el chat anterior) | 48 s | Eligió `consultar_planes` en lugar de `buscar_en_documentos`: el historial hablaba de materias. Respondió con correlativas. |
| 36 | La misma pregunta, en una sesión nueva | **280 s** | Eligió bien. La búsqueda tardó 3,3 s y encontró el documento (75 %). Pero devolvió **20 fragmentos (16.800 caracteres)** con porcentajes, números de chunk y nombres de archivo. El modelo informó solo 2.050 tokens de entrada (el texto completo ronda los 6.000: **Ollama lo recortó**) y generó **1.126 tokens en 270 s**, copiando la lista. |

## 4. Contexto y tokens

### 4.1 El presupuesto

`numCtx` 4096 es la ventana total: entrada más salida. Con el workflow anterior:

| Parte | Tamaño aproximado |
|---|---|
| Instrucciones (`systemMessage`) | ~650 tokens |
| Descripción y esquema de 11 herramientas | ~1.100 tokens |
| Historial (`contextWindowLength` 10 = hasta 10 intercambios) | 0 a más de 1.500 tokens |
| Respuesta de una herramienta | de 100 a más de 6.000 tokens |
| Salida del modelo | sin límite (`numPredict` sin definir) |

Lo fijo ya ocupaba casi la mitad. Una sola herramienta "grande" llenaba el resto:

- `buscar_en_documentos`: hasta 20 fragmentos de 1.500 caracteres. Flask solo limitaba a 4 resultados si no había "expandido" secciones de varias partes; con la expansión, devolvía todo.
- `consultar_calendario`: los tres calendarios completos, **unos 20.000 caracteres**. Cualquier pregunta de fechas desbordaba el contexto.
- `consultar_planes` con una materia común ("matemática"): 21 planes.

Las cifras en tokens son estimaciones (≈ 3,5 caracteres por token en español). Las exactas están en cada ejecución de n8n (`tokenUsage` del nodo Ollama Chat Model).

### 4.2 Qué pasa cuando no entra

Ollama no da error: **descarta parte de la entrada** para que entre en la ventana. Lo que se pierde puede incluir las instrucciones del `systemMessage`. Sin ellas, el modelo:

- no sabe que no debe mostrar porcentajes, chunks ni archivos;
- no sabe que debe resumir, y copia lo que recibe;
- tiene menos "memoria" de qué se le preguntó.

### 4.3 Cómo afecta al tiempo

- **Entrada más grande:** más prefill en cada vuelta. Es lineal y moderado (≈ 4 s por cada 1.000 tokens).
- **Salida más grande:** es lo que más pesa. Un modelo que copia una lista de 1.000 tokens tarda más de 4 minutos. Y lo hace justamente cuando recibe listas largas y perdió las instrucciones.
- **Modelo descargado:** Ollama lo saca de memoria tras 5 minutos sin uso (`keep_alive` por defecto). La siguiente consulta suma casi un minuto de carga.
- **Más vueltas:** cada herramienta extra es otra llamada completa al modelo. Una cadena "buscar el slug, después consultar" duplica el tiempo y es donde el modelo chico se equivoca.

### 4.4 Cómo afecta a la calidad

- **Elección de herramienta:** con 11 herramientas y descripciones parecidas, un modelo de 3B elige mal con frecuencia, y el historial lo sesga (ejecución 35).
- **Cadenas de pasos:** el protocolo "primero `consultar_materias`, después usar el slug exacto" no se cumplía (ejecuciones 33 y 34). Las evaluaciones públicas de llamadas a funciones ubican a `llama3.2:3b` entre los modelos débiles para esto.
- **Alucinación:** si la herramienta no trae el dato, el modelo tiende a completar con algo plausible. Hay que decirle explícitamente que no lo hay.
- **Ambigüedad:** cuando la consulta es genérica ("objetos"), el modelo no tiene forma de saber que hay varias materias si la herramienta no se lo dice.

## 5. Otros problemas encontrados en el workflow

- `consultar_ocupacion_aula` **nunca funcionó:** la API identifica las aulas con slugs que no se deducen del nombre (AULA 5 es `fortran`) y exige el parámetro `hasta`. Siempre respondía "ERROR 404".
- `consultar_aulas` fallaba al filtrar: usaba una variable inexistente (`materiasLimitadas`).
- Las herramientas devolvían mensajes técnicos ("ERROR 404", "Error en la búsqueda: …") que el modelo repetía.
- El calendario publicado por la API es el de **2024**: el modelo lo presentaba como vigente.
- Ramas sin uso: el chat trigger con una URL de ngrok vieja, y la rama de ingesta de PDF (ver sección 7).

## 6. Cambios aplicados

### 6.1 Workflow (n8n y `chatbot_unlp_v9.2.json`)

| Cambio | Efecto |
|---|---|
| **`consultar_materia`** reemplaza a `consultar_cartelera_materia`, `consultar_detalle_materia` y `consultar_horarios_aulas`. Recibe el nombre como lo escribió el estudiante y busca la materia en código (sin tildes, plurales, números romanos, siglas como "oo2" o "iso"). Un parámetro `tema` (finales, horarios, inicio, programa, avisos) limita lo que devuelve. | Una sola llamada en lugar de dos o tres; el modelo ya no maneja slugs. |
| Si el nombre coincide con varias materias, responde **AMBIGUA** con lo que las diferencia: año y semestre del plan, semestre en que se cursa y correlativas (de la API de planes). "objetos" devuelve Orientación a Objetos 1 (2.º año, correlativa Taller de Programación), Orientación a Objetos 2 (3.º año, correlativa OO1) y Programación Orientada a Objetos. "objetos 1" elige OO1. | El asistente orienta en lugar de fallar o elegir por el estudiante. |
| Si la cartelera no publica fechas de finales, lo dice explícitamente y sugiere el calendario. | Evita fechas inventadas. |
| `consultar_materias` busca con el mismo criterio y exige un texto. | Ya no devuelve las 20 primeras del abecedario. |
| `consultar_calendario` recibe `tema` y `carrera`, devuelve solo las secciones pedidas (tablas en una línea por fila, hasta 2.500 caracteres) y aclara el año del calendario. | De ~20.000 a menos de 2.700 caracteres. |
| `buscar_en_documentos`: como máximo 3 fragmentos de 700 caracteres, sin Markdown, porcentajes, chunks ni archivos, sin repetidos, con el título del documento como fuente y la indicación de responder con sus palabras. | De 16.800 a unos 2.500 caracteres como máximo. |
| `consultar_ocupacion_aula` busca el aula por nombre y pide las reservas de los próximos 7 días. `consultar_aulas` corregida. | Funcionan. |
| `consultar_novedades_general`: 5 noticias de 200 caracteres (antes 8 de 300). `consultar_planes`: como máximo 10 planes. | Menos tokens. |
| Respuestas de error homogéneas: `SIN_RESULTADOS`, `NO_DISPONIBLE` o `AMBIGUA`, con la instrucción de qué decir. Los 404 se distinguen de un servicio caído (`ignoreHttpStatusErrors`). | Sin errores técnicos en la respuesta. |
| `systemMessage` más corto (~270 palabras), con la regla de no inventar, la de AMBIGUA y una guía de qué herramienta usar (documentos para "propuesta de enseñanza", "bibliografía", "evaluación", años). | Menos tokens fijos, mejor elección. |
| Ollama: `numPredict` 512 y `keepAlive` 24h. AI Agent: `maxIterations` 5. Memoria: 4 intercambios (antes 10). | Tope a las respuestas desbocadas (como máximo ~2 min de generación), modelo siempre cargado, menos historial que sesga y ocupa contexto. |

Presupuesto estimado tras los cambios: ~1.400 tokens fijos (9 herramientas e instrucciones más cortas), hasta ~800 de historial y hasta ~800 por herramienta. Una vuelta típica queda por debajo de 3.000 tokens, con margen para la respuesta.

### 6.2 Backend (Flask)

- `/document/api/search` siempre devuelve como máximo 5 fragmentos (la herramienta de n8n usa los 3 primeros), sin textos repetidos, y agrega `titulo`.
- Prefijos de embeddings según el modelo: `search_document:` y `search_query:` para `nomic-embed-text` (antes se usaban los de e5, `passage:` y `query:`, que nomic no reconoce). **Los documentos ya cargados se indexaron con el prefijo anterior: hay que volver a cargarlos** (eliminar y subir desde el backoffice) para aprovechar la mejora.
- Detección de contenido repetido al subir (ver sección 8).

### 6.3 Docker Compose

- `OLLAMA_KEEP_ALIVE=24h` en el servicio `ollama` (configurable). Cubre también los embeddings que pide Flask.

## 7. Ingesta de documentos: la rama de n8n frente a la de Flask

| | Rama de n8n (desactivada) | Backoffice (Flask), la que se usa |
|---|---|---|
| Entrada | Formulario de n8n o webhook `pdf-ingestion` | Formulario del backoffice |
| Extracción | Texto plano del PDF (Default Data Loader) | `pymupdf4llm` a Markdown, conserva títulos y tablas |
| Fragmentos | Cada 1.500 caracteres con 250 de solapamiento, sin mirar secciones | Por secciones (títulos), partidas en párrafos si pasan de 1.500 |
| Embeddings | Google Gemini (servicio externo, requiere clave) | HuggingFace e5 si hay `HUGGINGFACE_API_TOKEN`; si no, Ollama `nomic-embed-text` (local) |
| Colección de Qdrant | `backup` | `docs` |
| Metadatos | Solo el nombre del archivo | `document_id`, título, sección, jerarquía, huella del contenido |
| Quién la lee | **Nadie** | `buscar_en_documentos` → `/document/api/search` |

La nota del workflow la presenta como respaldo "en caso de error en la generación de embeddings del backend", pero no lo es: la búsqueda lee solo `docs`, con embeddings de nomic, que no se pueden comparar con los de Gemini; y esos documentos no tendrían `document_id`, así que el backoffice no los listaría ni podría borrarlos. Por eso la carga desde el backoffice funciona con esa rama desactivada. **Recomendación:** eliminar la rama (y el webhook `delete-document`, también sin uso) o documentarla como experimento.

Dos limitaciones del backend que quedan documentadas:

- La colección `docs` se crea con 768 dimensiones (las de nomic). Si se configura `HUGGINGFACE_API_TOKEN`, e5-large genera vectores de 1.024 y la carga falla. Usar e5 implica una colección nueva y volver a cargar todo.
- Los fragmentos no llevan el contexto de la parte del documento a la que pertenecen. El PDF de ejemplo de Matemática 3 contiene **dos versiones casi iguales** (1.er y 2.º cuatrimestre); sus "Evaluación" o "Cronograma" llegan al modelo sin saber de cuál son. Mejora posible: que el fragmentador agregue al texto el título principal del documento o de la parte.

## 8. Documentos con el mismo contenido

### 8.1 Causas

1. **El mismo PDF subido con otro título y otro nombre de archivo.** El backoffice comparaba el hash del archivo contra los archivos de los documentos de la base; si el archivo cambió de bytes (se volvió a guardar) o el documento original no estaba en la base, pasaba. Además, el id de cada fragmento se calcula con el nombre de archivo, así que con otro nombre no se pisan: quedan dos copias.
2. **Fragmentos huérfanos en Qdrant.** `reset-db` borra la tabla de documentos pero no Qdrant. Esos fragmentos siguen apareciendo en las búsquedas, y un documento nuevo puede recibir el mismo `document_id` que uno huérfano.
3. **Contenido repetido dentro de un mismo PDF** (el caso de Matemática 3).

### 8.2 Solución aplicada

- **Al subir**, antes de indexar:
  - Una **huella** del texto extraído (normalizado: sin formato, tildes ni mayúsculas) se guarda en los metadatos de cada fragmento. Si ya existe en Qdrant, se rechaza la carga **antes de calcular los embeddings**, que es lo lento.
  - Si la huella no coincide (copias casi idénticas, o documentos cargados antes de este cambio, que no tienen huella), se comparan los 5 fragmentos más largos con el más parecido de Qdrant. Si al menos 4 coinciden con un mismo documento (mismo texto o similitud ≥ 0,99), se rechaza.
  - El mensaje indica el documento existente o, si es un índice huérfano, su `document_id`.
- **Al buscar**, se descartan los fragmentos con el mismo texto normalizado (en Flask y otra vez en la herramienta de n8n).
- **Para los huérfanos**, el comando `flask --app app.py qdrant-orphans` lista los `document_id` de Qdrant sin documento en la base, o cuyo título indexado no coincide con el de la base (id reutilizado tras reiniciar la base). Solo lee; borrarlos es una operación destructiva que ejecuta una persona (ver `backend-flask/README.md`). El mensaje de rechazo también compara el título, para no nombrar al documento equivocado.
- **Efecto secundario aceptado:** una versión nueva muy parecida a la anterior (la propuesta del año siguiente con las mismas secciones largas) se rechaza; el mensaje indica eliminar antes la anterior.

Alternativa descartada: agregar una columna de huella a la tabla `documents`. Sin migraciones, un cambio de esquema exige `reset-db` (D-017); la huella en los metadatos de Qdrant no toca el esquema.

## 9. ¿Conviene sumar otro agente?

### 9.1 Qué sería

n8n permite dos formas:

- **Agente orquestador con sub-agentes como herramientas** (nodo AI Agent Tool): el agente principal delega, por ejemplo, en un agente de "materias y calendario" y otro de "documentos", cada uno con sus herramientas y su prompt. Se pueden anidar.
- **Clasificador y ramas** (nodo Text Classifier o un modelo chico, y un Switch): primero se clasifica la consulta y después responde el agente especializado de esa rama.

### 9.2 Qué mejoraría

- Cada agente vería menos herramientas y un prompt específico: un modelo chico elige mejor entre 3 herramientas que entre 9.
- Los prompts se ajustan por separado: hoy, mejorar el caso "documentos" puede empeorar el caso "materias".
- Con buen hardware, se podrían usar modelos distintos: uno chico y rápido para clasificar y uno más capaz para responder.

### 9.3 Qué empeoraría

- **Tiempo:** cada agente suma al menos una llamada al modelo. Un orquestador con sub-agente hace como mínimo 4 llamadas (orquestador decide, sub-agente decide, sub-agente responde, orquestador responde) frente a 2 de hoy. En el hardware actual eso duplica la latencia, que es justamente el problema principal.
- **Errores en cadena:** si el clasificador se equivoca, el agente correcto nunca ve la consulta. Con un modelo de 3B, el clasificador tiene la misma debilidad que el agente actual.
- **Memoria e historial:** hay que decidir quién guarda la conversación y cómo se pasa el contexto entre agentes.
- **Mantenimiento y pruebas:** más prompts y más caminos que probar, en un equipo chico.

### 9.4 Lo que no resuelve

Los problemas observados no eran de "inteligencia del orquestador" sino de **datos mal preparados**: slugs que había que adivinar, listas enormes, errores mal clasificados. Eso se resolvió de forma determinista en las herramientas, que es más rápido, más barato y más confiable que agregar otro modelo. La "inteligencia" en las consultas a las APIs (buscar la materia por nombre, unir datos de varias fuentes, detectar ambigüedad, filtrar el calendario) se consigue mejor con código que con otro agente.

### 9.5 Recomendación

Es una mejora real **solo con hardware que lo soporte y cuando el dominio crezca** (preguntas frecuentes, trámites, más fuentes). En orden:

1. **Ahora:** herramientas deterministas y compactas (hecho). Medir con un conjunto fijo de preguntas de prueba (las de este informe y otras), registrando acierto y tiempo.
2. **Con GPU o un servidor más potente:** primero, **un modelo mejor y un contexto mayor**, sin cambiar la arquitectura: un modelo de 7B a 14B con buen soporte de herramientas y `numCtx` de 8.192 o más. Es el cambio con más impacto por menos trabajo.
3. **Si aun así la elección de herramientas falla, o hay muchas más herramientas:** un clasificador previo, idealmente sin modelo (palabras clave o embeddings de la consulta contra ejemplos), que elija qué subconjunto de herramientas ve el agente. No suma llamadas al modelo.
4. **Recién después:** orquestador con 2 o 3 sub-agentes (materias y calendario; documentos; institucional y preguntas frecuentes), con una sola memoria por `sessionId` y una sola respuesta final. Compararlo contra el paso 2 con el mismo conjunto de preguntas antes de adoptarlo.

Otra mejora que no requiere agentes: guardar en caché las respuestas de las APIs que cambian poco (listado de materias, planes de 217 kB, calendario), que hoy se descargan en cada consulta.

### 9.6 Fuentes

- n8n, [AI Agent Tool node](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolaiagent) y [AI Agent node](https://docs.n8n.io/integrations/builtin/cluster-nodes/root-nodes/n8n-nodes-langchain.agent).
- Anthropic, [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): empezar por la solución más simple; el patrón de enrutamiento sirve cuando hay categorías claras y la clasificación es confiable.
- [Berkeley Function-Calling Leaderboard](https://gorilla.cs.berkeley.edu/leaderboard) y [CallNavi](https://arxiv.org/pdf/2501.05255): rendimiento bajo de modelos de 3B o menos en llamadas a funciones (en CallNavi, `llama3.2:3b` queda entre los más débiles).

## 10. Pendiente y verificación

- **No verificado en el sistema real** (n8n estaba caído al terminar): repetir las preguntas de la sección 3 con `docker compose up` y revisar en cada ejecución el `tokenUsage` y la duración.
- Volver a cargar los documentos desde el backoffice (prefijos nuevos y huella).
- Ejecutar `flask --app app.py qdrant-orphans` y decidir si se borran los huérfanos.
- Decidir si se elimina la rama de ingesta de n8n y el chat trigger con ngrok.
- El calendario de la API es el de 2024: avisar a quien lo publique, o tomarlo de otra fuente.
