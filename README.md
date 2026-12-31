# Asistente conversacional · Facultad de Informática (UNLP)

Proyecto de TTPS (Grupo 1). Es un asistente con IA que responde consultas académicas e institucionales de los estudiantes, como cursadas, finales, cartelera, horarios, aulas y trámites. El MVP tiene dos partes:

- **Interfaz de chat web** para estudiantes, anónima y sin registro. Usa Ionic/Angular para integrarse después en la app de la Facultad.
- **Backoffice** para administradores: documentos, usuarios, estado del sistema, conversaciones (registro, listado, detalle y favoritas) y preguntas frecuentes.

Los requisitos están en [`context/referencias/SRS.md`](context/referencias/SRS.md) y el backlog en Taiga (proyecto `TTPS`). El canal WhatsApp del sistema anterior **está deprecado y no se desarrolla** (ver [D-002](context/decisiones.md)).

---

## Arquitectura

```
Estudiante ─► frontend (Ionic/Angular) ─► backend-flask :5000 ─► n8n :5678 (agente IA + tools) ─► API Gestión Docente (UNLP)
                                               │                    │
Administrador ─► backoffice (Flask/Jinja) ─────┤                    └─► backend-flask /document/api/search
                                               ├─► PostgreSQL :5432 (usuarios, conversaciones, documentos, preguntas frecuentes, configuración)
                                               └─► Qdrant :6333 (embeddings de los documentos)
```

| Componente                   | Carpeta                            | Stack                                                                                                                                                                               |
| ---------------------------- | ---------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend de chat             | `frontend/`                        | Angular 22, Ionic 9, TypeScript 6, Vitest, ESLint                                                                                                                                   |
| Backend y backoffice         | `backend-flask/`                   | Flask 3, flask-sqlalchemy-lite, PostgreSQL 15, qdrant-client, pymupdf4llm, embeddings `nomic-embed-text` (Ollama)                                        |
| Orquestador IA               | `n8n/`                             | n8n con agente LangChain. Workflow activo: `n8n/workflows/chatbot_unlp_v9.3.json`. Modelo conectado: Ollama (`asistente-unlp`, creado a partir de `qwen3:4b-instruct`); Gemini queda como nodo alternativo sin conectar |
| Inferencia local             | `docker-compose.yml`, perfil `llm` (CPU) o `llm-gpu` | Ollama (`qwen3:4b-instruct`, `nomic-embed-text`)                                                                                                                                             |
| Acceso de agentes al backlog | `docker-compose.yml`, perfil `mcp` | `pytaiga-mcp` v2.1.0 (ver [Integración con Taiga](#integración-con-taiga-mcp))                                                                                                      |

## Estado actual

| Parte                          | Estado                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend                       | Chat contra la API real de `backend-flask`: envío, procesando, cancelar, errores con Reintentar, Markdown, recuperación de la conversación (24 h en el dispositivo), nueva conversación, botón flotante, widget, pantalla completa, móvil e identidad visual. Spec: [`context/specs/frontend-chat.md`](context/specs/frontend-chat.md) |
| `backend-flask`                | Backoffice con login, administradores, carga de documentos (fragmentado, embeddings, Qdrant), estado de servicios y modo pausa. API pública de chat en `/api/v1/chat` (US #16): enviar, recuperar, cancelar y cerrar. Contrato: [`context/specs/backend-api-chat.md`](context/specs/backend-api-chat.md)                               |
| Conversaciones (RF 07 a RF 11) | Modelos, listado con filtros y favoritos, detalle y título automático                                                                                                                                                                                                                                          |
| Preguntas frecuentes           | Propuesta para el cliente, fuera del SRS: lista, chips y "Preguntar sobre esto" en el chat; gestión en el backoffice, con panel de posiciones; sugerencias a partir de las consultas reales. Uso: [Preguntas frecuentes](#preguntas-frecuentes). Spec: [`context/specs/faq.md`](context/specs/faq.md) |
| n8n                            | Workflow activo `chatbot_unlp_v9.3.json` (en n8n: "Ingesta Universal PDFs - Optimizado"): agente con Ollama, memoria de los últimos turnos por `sessionId` (hasta 1500 tokens), 9 herramientas, contexto de la pregunta frecuente elegida (D-026) y una salvaguarda contra datos inventados (D-022 a D-024). Se configura según [Configurar n8n](#configurar-n8n) |

El estado detallado, el siguiente paso y los problemas conocidos están en [`context/estado.md`](context/estado.md).

## Documentación del proyecto

| Ubicación                                               | Contenido                                                                                   |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md)     | Reglas para los agentes de código                                                           |
| [`context/estado.md`](context/estado.md)                | Estado actual, siguiente paso y pendientes                                                  |
| [`context/decisiones.md`](context/decisiones.md)        | Registro de decisiones (D-NNN)                                                              |
| [`context/specs/`](context/specs/)                      | Specs de cambios grandes                                                                    |
| [`context/referencias/`](context/referencias/README.md) | SRS, trazabilidad, identidad visual y mockups. Si se contradicen: SRS > historias > mockups |

---

## Requisitos

- Docker y Docker Compose.
- Node.js (LTS reciente) y npm, para el frontend (fuera de docker).
- Python 3.12 o superior y [Poetry](https://python-poetry.org/), para correr `backend-flask` o sus tests fuera de Docker.
- Para el modelo de IA: Ollama con el perfil `llm` (CPU) o `llm-gpu` (GPU NVIDIA) de Docker Compose (es el que usa el workflow activo). Opcional: una API key de [Google Gemini](https://aistudio.google.com/api-keys) u otro servicio, si se conecta en lugar de Ollama.

## Variables de entorno

```bash
cp .env.example .env
```

| Variable                                                    | Uso                                                                                                                                                                                       |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SECRET_KEY`                                                | Firma las sesiones de Flask: sin ella no funciona el login del backoffice                                                                                                                                                                         |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME`                         | PostgreSQL                                                                                                                                                                                |
| `N8N_HOST`, `N8N_URL`, `N8N_WEBHOOK_ASK` | Conexión de Flask con n8n. `N8N_WEBHOOK_ASK` es el webhook del agente, el único que usa la API de chat: `http://n8n:5678/webhook/chatbot-unlp` |
| `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_EMBEDDING_MODEL`      | Opcional, inferencia local. `OLLAMA_MODEL` decide el modelo del agente: usar `qwen3:4b-instruct-2507-q4_K_M`, no `qwen3:4b` (D-020). Ver [Modelo de IA: CPU o GPU](#modelo-de-ia-cpu-o-gpu) |
| `OLLAMA_NUM_PARALLEL` | Opcional, consultas que atiende a la vez cada modelo (1 por defecto; las demás esperan). Cada una reserva su propio contexto en memoria: subirlo solo si sobra |
| `FAQ_SUGGESTION_SIMILARITY`, `FAQ_SUGGESTION_MIN_CONVERSATIONS` | Opcional: umbral de similitud (0.80) y mínimo de conversaciones (3) de las sugerencias de preguntas frecuentes. Ver `backend-flask/README.md` |
| `TAIGA_API_URL`, `TAIGA_USERNAME`, `TAIGA_PASSWORD`         | Opcional, solo para el MCP de Taiga de los agentes                                                                                                                                        |

`.env` está en `.gitignore`: nunca se versiona (RNF 03).

---

## Frontend

```bash
cd frontend
npm install
npm start          # ng serve → http://localhost:4200
npm test           # tests unitarios (Vitest)
npm run lint
npm run build      # genera www/
```

También se puede levantar compilado (nginx en http://localhost:4200) con el perfil `frontend` de Docker Compose:

```bash
docker compose --profile frontend up --build

docker compose up --build frontend
```

Sirve el build de producción: para desarrollar conviene `npm start`, que recarga al guardar. Con el sistema completo, ver [Sistema completo con Docker](#sistema-completo-con-docker).

Con la CLI de Ionic instalada también se puede usar `ionic serve` (puerto 8100), aunque la API solo acepta el origen `http://localhost:4200` (CORS). El frontend usa la API de chat de `backend-flask` en `http://localhost:5000/api/v1/chat` (`src/environments/`): levanta el sistema completo con Docker.

## Sistema completo con Docker

```bash
docker compose --profile "" --profile llm up --build    # flask, postgres, n8n, qdrant y Ollama (con la descarga de modelos)
```

Flask crea y actualiza las tablas al arrancar, sin borrar datos. La primera vez hay que cargar además los datos iniciales (el superadministrador y los estados de respuesta):

```bash
docker compose exec flask flask --app app.py reset-db
```

Este comando **borra y recrea** la base: solo para una instalación nueva o para empezar de cero en desarrollo.

### Actualizar una instalación existente

No hace falta `reset-db`: los datos se conservan. Con los servicios levantados:

1. Guarda una copia de seguridad de la base, fuera del repositorio:

   ```bash
   docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > ../respaldo.sql
   ```

2. Reconstruye Flask: `docker compose up -d --build flask`. Al arrancar actualiza la base: `docker compose logs flask` debe mostrar `Base de datos en la revisión …`. Si usas el perfil `frontend`, reconstruye también ese servicio.
3. Reemplaza el workflow de n8n por el del repositorio y publícalo (ver [Configurar n8n](#configurar-n8n)). n8n no toma los cambios del archivo por su cuenta.

### Perfiles

Los servicios base (flask, postgres, n8n, qdrant) tienen el perfil vacío `""`: se levantan con `docker compose up` sin perfiles, pero si se pasa algún `--profile` hay que agregar también `--profile ""` para incluirlos. Por ejemplo, todo junto con el frontend:

```bash
docker compose --profile "" --profile llm --profile frontend up --build
```

### Modelo de IA: CPU o GPU

Hay dos perfiles y se usa uno por vez. Comparten los modelos descargados (`ollama_data/`) y el nombre `ollama`, así que n8n y Flask no cambian.

| Perfil    | Para                                                                     | Contexto | Tope de la respuesta |
| --------- | ------------------------------------------------------------------------ | -------- | -------------------- |
| `llm`     | Cualquier equipo                                                         | 4096     | 768                  |
| `llm-gpu` | GPU NVIDIA con 6 GB de memoria o más (en otro equipo no arranca)         | 8192     | 1024                 |

```bash
docker compose --profile "" --profile llm-gpu up --build
```

`llm-gpu` necesita el driver de NVIDIA y `nvidia-container-toolkit` en el equipo. En Arch o CachyOS (en Windows, Docker Desktop con WSL2 ya lo incluye):

```bash
sudo pacman -S nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

Para no escribir los perfiles cada vez, define en `.env` `COMPOSE_PROFILES=,llm-gpu` (o `,llm`; la coma inicial incluye los servicios base) y usa `docker compose up`.

Para cambiar de perfil, quita antes el contenedor del otro (los modelos no se borran):

```bash
docker compose rm -sf ollama ollama-init            # antes de pasar a llm-gpu
docker compose rm -sf ollama-gpu ollama-init-gpu    # antes de pasar a llm
```

Al arrancar, `ollama-init` (o `ollama-init-gpu`) descarga el modelo de `OLLAMA_MODEL`, crea a partir de él `asistente-unlp`, que es el que usa n8n, con los límites del perfil, y lo deja cargado junto con el de embeddings. Para probar otro modelo basta con cambiar `OLLAMA_MODEL` en `.env` y volver a levantar: debe admitir herramientas y no razonar antes de responder (D-020). Los límites se cambian con `OLLAMA_CPU_NUM_CTX`, `OLLAMA_CPU_NUM_PREDICT`, `OLLAMA_GPU_NUM_CTX` y `OLLAMA_GPU_NUM_PREDICT`.

Para saber de qué modelo sale `asistente-unlp`: `docker compose logs ollama-init` (o `ollama-init-gpu`).

Para comprobar la GPU, `docker exec ollama ollama ps` debe mostrar `100% GPU` en la columna `PROCESSOR`. Si muestra un reparto con la CPU, el modelo no entra en la memoria de video y responde bastante más lento: baja `OLLAMA_GPU_NUM_CTX`.

| Servicio           | URL                             | Acceso                                                 |
| ------------------ | ------------------------------- | ------------------------------------------------------ |
| Backoffice (Flask) | http://localhost:5000           | `admin@gmail.com` / `admin123` (creado por `reset-db`) |
| n8n                | http://localhost:5678           | Cuenta local de n8n                                    |
| Qdrant             | http://localhost:6333/dashboard | —                                                      |

### Configurar n8n

El workflow activo es `n8n/workflows/chatbot_unlp_v9.3.json` (en n8n se llama "Ingesta Universal PDFs - Optimizado"). Las versiones anteriores están en el historial de git.

1. Importar `chatbot_unlp_v9.3.json` (**Workflows → Import from file**). Si ya hay una versión anterior importada, reemplazarla.
2. Crear la credencial **"Ollama account"** con Base URL `http://ollama:11434` (el mismo con los perfiles `llm` y `llm-gpu`) y asignarla al nodo "Ollama Chat Model". No usar `host.docker.internal`: desde el contenedor de n8n puede no llegar (firewall del host).
3. Comprobar lo que ya trae el archivo:
   - Webhook `POST /webhook/chatbot-unlp`, que es el que llama Flask (`N8N_WEBHOOK_ASK`).
   - "Ollama Chat Model": `asistente-unlp`, `temperature` 0.2 y `keepAlive` 24h. No agregar `numCtx` ni `numPredict` en el nodo: los define el perfil de Compose (ver [Modelo de IA: CPU o GPU](#modelo-de-ia-cpu-o-gpu)) y el valor del nodo los pisaría. El porqué de los límites está en D-018, D-020 y D-021. Para probar el agente: `context/specs/agente-casos-prueba.md`.
   - "Simple Memory": ventana de 6, con la clave `sessionId` que envía Flask (el ID de la conversación).
   - Salvaguarda ("Revisar respuesta" y "¿Verificada?"): si el agente da fechas, horarios o aulas, o dice que no hay datos, sin haber usado una herramienta (el listado de documentos no cuenta: solo da títulos), borra esa respuesta de la memoria y reintenta una vez, con los últimos turnos resumidos como texto. Si el tema suele estar en un documento, el reintento pide buscar ahí. Si vuelve a fallar, responde un mensaje fijo (D-022) o, en una respuesta propuesta para el backoffice, la deja vacía. Los datos copiados de la pregunta frecuente elegida cuentan como respaldo (D-026). También frena las respuestas vacías o que copian las instrucciones, y quita los nombres de herramientas (D-023).
   - "AI Agent1" tiene un tope de 1500 tokens de historial ("Max Tokens To Read From Memory"). "AI Agent1" y "AI Agent reintento" deben ser de la versión 3.1 del nodo: las anteriores no guardan en la memoria las llamadas a herramientas y el modelo deja de usarlas (D-023).
   - Herramientas que consultan los documentos: `buscar_en_documentos` → `http://flask:5000/document/api/search` y `consultar_documentos_disponibles` → `http://flask:5000/document/api/list`. Dentro de Docker se usan nombres de servicio, no `localhost`.
4. Activar (publicar) el workflow.
5. Para usar otro servicio de inferencia (local o externo) en lugar de Ollama: cargar su credencial y conectar su nodo como modelo de los dos agentes ("AI Agent1" y "AI Agent reintento"), en lugar de "Ollama Chat Model".

Herramientas del agente: `consultar_materia` (cartelera, horarios, inicio y programa de una materia, buscada por el nombre que escribe el estudiante; si hay varias, responde con sus diferencias), `consultar_materias`, `consultar_calendario`, `consultar_planes`, `consultar_novedades_general`, `consultar_ocupacion_aula`, `consultar_aulas`, `buscar_en_documentos` y `consultar_documentos_disponibles`. Devuelven textos cortos a propósito: el contexto del modelo es chico.

### Cargar documentos

En el backoffice, **Documentos → Nuevo documento**, con un título obligatorio y que no esté en uso. Los PDF se dividen por secciones, se generan embeddings con el prefijo que espera `nomic-embed-text` (`search_document: ` y `search_query: `) y se indexan en la colección `docs` de Qdrant. Si cambia el modelo o el prefijo de embeddings, hay que borrar los documentos y volver a subirlos: los vectores viejos son incompatibles (los cargados antes del 2026-12-19 usan el prefijo de e5).

No se puede cargar dos veces el mismo contenido, aunque cambien el título o el nombre del archivo: se compara una huella del texto y, si no coincide, los fragmentos más largos contra los ya indexados. Ver `backend-flask/README.md` para el recorrido completo de un documento y los fragmentos huérfanos en Qdrant.

### Preguntas frecuentes

- **En el chat:** se muestran hasta 6. Al elegir una, la respuesta aparece al instante, sin pasar por el modelo. "Preguntar sobre esto" envía la consulta siguiente con esa pregunta como contexto.
- **En el backoffice:** sección **Preguntas frecuentes**. El chat solo muestra las activas, en el orden del panel de posiciones.
- **Sugerencias:** se activan en **Pausa del sistema** y se piden en **Preguntas frecuentes → Sugerencias**. Agrupan consultas parecidas de los estudiantes; "Pedir respuesta propuesta" le pide una respuesta al agente. La propuesta queda inactiva hasta que una persona la revise y la active. Si el agente no puede verificar los datos, la respuesta se escribe a mano.

Las sugerencias necesitan Ollama; la respuesta propuesta, además, el workflow de n8n publicado. Comandos y calibración del umbral: [`backend-flask/README.md`](backend-flask/README.md#preguntas-frecuentes).

### Probar el chat contra el backend real

Con el sistema levantado con el perfil `llm` o `llm-gpu` (ver [Sistema completo con Docker](#sistema-completo-con-docker)) y el workflow de n8n activo, corre `npm start` en `frontend/` y abre http://localhost:4200: el botón flotante abre el asistente.

### Comandos útiles

```bash
docker compose up -d                       # en segundo plano
docker compose logs -f flask               # logs de un servicio
docker compose exec flask python -m src.core.test_carga_db   # cargar conversaciones de ejemplo
docker compose up --build flask            # reconstruir Flask tras cambios
docker compose exec flask alembic current  # versión del esquema de la base
docker compose down                        # parar los servicios base
docker compose --profile "" --profile llm down   # parar todo, con Ollama (o --profile llm-gpu)
docker compose stop ollama                 # parar Ollama (ollama-gpu con el perfil llm-gpu)
```

---

## Integración con Taiga (MCP)

Los agentes de código leen el backlog de Taiga con el servidor MCP `taiga` (`pytaiga-mcp` v2.1.0). El servidor corre con docker compose, en el servicio `taiga-mcp` del perfil `mcp`. La política de permisos y sus motivos están en [`context/decisiones.md`](context/decisiones.md) (D-001).

- **Qué puede hacer el agente:** leer historias, tareas, issues, épicas, sprints y wiki; crear historias, tareas, issues y páginas de wiki (de a una, con la etiqueta `agente`); añadir comentarios.
- **Qué no puede hacer:** modificar ni eliminar nada (incluidos sus comentarios), crear sprints, crear en lote ni subir adjuntos. Tampoco listar proyectos: `list_projects` devuelve proyectos ajenos, así que un proyecto se ubica por su slug con `resolve`.

### 1. Crear tu usuario de agente (una vez por persona)

1. Crea una cuenta de Taiga con un correo distinto del personal (p. ej. un alias `+taiga-agente`) y el usuario `agente-<tu-nombre>`.
2. Pide a un administrador del proyecto `TTPS` que te invite desde **Admin → Miembros** con el rol **"Agente"**. Ese rol es lo que impide modificar y eliminar.
3. Inicia sesión una vez en la web con esa cuenta y acepta la invitación.

No compartas tu usuario de agente.

### 2. Configurar las credenciales

En `.env`, con los datos de **tu usuario de agente**, nunca los de tu cuenta personal:

```dotenv
TAIGA_API_URL=https://api.taiga.io   # valor de .env.example (o la URL de un Taiga propio)
TAIGA_USERNAME=agente-<tu-nombre>
TAIGA_PASSWORD=<tu-contraseña>
```

Las credenciales no van en `docker-compose.yml`, `.mcp.json`, `context/`, la wiki ni el chat con el agente.

### 3. Construir y conectar

```bash
docker compose --profile mcp build taiga-mcp
```

El servidor usa transporte `stdio`, así que no queda corriendo de fondo. Claude Code lo lanza cuando lo necesita, según lo que está en `.mcp.json` (`docker compose run --rm -T --no-deps taiga-mcp`). La primera vez hay que aprobar el servidor `taiga`. Los permisos de cada herramienta están en `.claude/settings.json`: lectura, creación y comentarios permitidos; modificación, borrado, lotes, sprints y listado de proyectos bloqueados.

### 4. Verificar

1. En Claude Code, `/mcp` debe mostrar `taiga` como conectado.
2. «Muéstrame la historia #<ref> de Taiga» debe responder.
3. «Cambia el estado de la historia #<ref>» debe ser rechazado por Claude Code.
4. Con tu usuario de agente en la web de Taiga, editar una historia no debe estar permitido.

### Actualizar el MCP

1. Revisa el changelog de la nueva versión y su lista de herramientas.
2. Clasifica las herramientas nuevas según D-001 y actualiza `.claude/settings.json`.
3. Cambia la versión fijada en `docker-compose.yml` (`build: …#vX.Y.Z`), reconstruye y repite la verificación.

---

## Solución de problemas

| Síntoma                                                                | Causa probable                                                                                                                                                   |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| n8n: `model 'asistente-unlp' not found`                                | No terminó `ollama-init`: ver `docker compose logs ollama-init` (o `ollama-init-gpu`) |
| `The container name "/ollama" is already in use`                      | Quedó el contenedor del otro perfil: ver [Modelo de IA: CPU o GPU](#modelo-de-ia-cpu-o-gpu) |
| Flask no conecta con Qdrant o n8n con Flask                            | Se usó `localhost` dentro de Docker: usar `http://qdrant:6333` y `http://flask:5000`                                                                             |
| Error `SQLITE_CORRUPT` en n8n                                          | Base de n8n corrupta: borrar `n8n/data/database.sqlite`, reiniciar, reimportar el workflow y volver a crear las credenciales (se pierden todos los datos de n8n) |
| Flask se detiene al arrancar con "La base existe, pero está incompleta" | La base es anterior a las migraciones y le falta algo: el mensaje dice qué. No se modificó nada (ver [Migraciones de la base](backend-flask/README.md#migraciones-de-la-base)) |
| Flask se detiene al arrancar con "La base está en la revisión …, que este código no tiene" | La base se migró desde otra rama: vuelve a esa rama o integra su migración. No se modificó nada |
| "Preguntar sobre esto" pierde el tema, o la respuesta propuesta falla siempre | El workflow publicado en n8n es anterior al del repositorio: reemplazarlo y publicarlo |
| Resultados de búsqueda duplicados                                      | El documento se indexó más de una vez: eliminarlo desde el backoffice y volver a subirlo                                                                         |
| Resultados poco relevantes                                             | Documentos indexados sin los prefijos actuales o con otro modelo de embeddings: volver a subirlos                                                                |
| El frontend muestra "Servicio de la facultad fuera de servicio"        | No hay backend en `localhost:5000`, o el backend no responde con CORS                                                                                            |
| `/mcp` muestra `taiga` desconectado                                    | No se construyó la imagen (`--profile mcp build`) o Docker no está corriendo                                                                                     |
| Error de autenticación del MCP                                         | Credenciales incorrectas en `.env`, o la cuenta del agente aún no aceptó la invitación                                                                           |
| "Permission denied" de Taiga al crear                                  | El usuario del agente no tiene el rol "Agente" o al rol le falta el permiso _añadir_                                                                             |
| Claude Code pide confirmación para una herramienta `taiga` desconocida | Una versión nueva del MCP agregó herramientas: clasificarlas según D-001 antes de aprobarlas                                                                     |
