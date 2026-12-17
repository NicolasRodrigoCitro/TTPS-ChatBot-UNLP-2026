# Asistente conversacional · Facultad de Informática (UNLP)

Proyecto de TTPS (Grupo 1). Es un asistente con IA que responde consultas académicas e institucionales de los estudiantes, como cursadas, finales, cartelera, horarios, aulas y trámites. El MVP tiene dos partes:

- **Interfaz de chat web** para estudiantes, anónima y sin registro. Usa Ionic/Angular para integrarse después en la app de la Facultad.
- **Backoffice** para administradores: documentos, usuarios, estado del sistema y, según el SRS, registro, listado, detalle y favoritos de conversaciones.

Los requisitos están en [`context/referencias/SRS.md`](context/referencias/SRS.md) y el backlog en Taiga (proyecto `TTPS`). El canal WhatsApp del sistema anterior **está deprecado y no se desarrolla** (ver [D-002](context/decisiones.md)).

---

## Arquitectura

```
Estudiante ─► frontend (Ionic/Angular) ─► backend-flask :5000 ─► n8n :5678 (agente IA + tools) ─► API Gestión Docente (UNLP)
                                               │                    │
Administrador ─► backoffice (Flask/Jinja) ─────┤                    └─► backend-flask /document/api/search
                                               ├─► PostgreSQL :5432 (usuarios, documentos, configuración)
                                               └─► Qdrant :6333 (embeddings de los documentos)
```

| Componente                   | Carpeta                            | Stack                                                                                                                                        |
| ---------------------------- | ---------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend de chat             | `frontend/`                        | Angular 22, Ionic 9, TypeScript 6, Vitest, ESLint                                                                                            |
| Mock del backend de chat     | `backend-falso/`                   | Flask 3, Poetry. Simula los endpoints que consume el frontend                                                                                |
| Backend y backoffice         | `backend-flask/`                   | Flask 3, flask-sqlalchemy-lite, PostgreSQL 15, qdrant-client, pymupdf4llm, embeddings `intfloat/multilingual-e5-large` (HuggingFace o local) |
| Orquestador IA               | `n8n/`                             | n8n con agente LangChain. Modelos: Groq, Gemini u Ollama. Los workflows exportados están en `n8n/workflows/`                                 |
| Inferencia local (opcional)  | `docker-compose.yml`, perfil `llm` | Ollama (`llama3.2`, `nomic-embed-text`)                                                                                                      |
| Acceso de agentes al backlog | `docker-compose.yml`, perfil `mcp` | `pytaiga-mcp` v2.1.0 (ver [Integración con Taiga](#integración-con-taiga-mcp))                                                               |

## Estado actual (rama `frontend`)

| Parte                          | Estado                                                                                                                                                                                                                                                                                                                                                                                                                      |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend                       | Hechos: chat con indicador de carga, error con reintento, scroll automático, preguntas frecuentes (panel y modal), nueva conversación con confirmación y modo oscuro. **Solo funciona contra `backend-falso`.** Las URLs están fijas a `http://localhost:5000` y el timeout es de 3 s. Todavía no guarda la conversación en el dispositivo (RF 01) ni aplica la [identidad visual](context/referencias/diseno/identidad.md) |
| `backend-flask`                | Backoffice con login, administradores, carga de documentos (fragmentado, embeddings, Qdrant), estado de servicios y modo pausa. El único endpoint de chat, `POST /api/chat`, está en el controlador heredado de WhatsApp y no coincide con el contrato que usa el frontend (`/api/v1/*`, CORS)                                                                                                                              |
| Conversaciones (RF 07 a RF 11) | Implementadas en la rama `dev`: modelos, listado con filtros y favoritos, y detalle. No están en esta rama                                                                                                                                                                                                                                                                                                                  |
| n8n                            | El workflow más reciente es `chatbot_unlp v9.1.json`. Hay que revisar sus credenciales y URLs antes de usarlo (ver más abajo)                                                                                                                                                                                                                                                                                               |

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
- Node.js (LTS reciente) y npm, para el frontend.
- Python 3.12 o superior y [Poetry](https://python-poetry.org/), para `backend-falso` o para correr `backend-flask` fuera de Docker.
- Una API key de [Groq](https://console.groq.com/) o [Google Gemini](https://aistudio.google.com/api-keys), u Ollama local, para el modelo de IA.
- Opcional: un token de [HuggingFace](https://huggingface.co/) para generar embeddings más rápido (sin token se generan en local, más lento).

## Variables de entorno

```bash
cp .env.example .env
```

| Variable                                                    | Uso                                                                                                                  |
| ----------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `SECRET_KEY`                                                | Sesiones de Flask                                                                                                    |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME`                         | PostgreSQL                                                                                                           |
| `N8N_HOST`, `N8N_URL`, `N8N_WEBHOOK_ASK`, `N8N_WEBHOOK_PDF` | Conexión de Flask con n8n. `N8N_WEBHOOK_ASK` es el webhook del agente, p. ej. `http://n8n:5678/webhook/chatbot-unlp` |
| `HUGGINGFACE_API_TOKEN`                                     | Opcional, embeddings vía API                                                                                         |
| `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_EMBEDDING_MODEL`      | Opcional, inferencia local                                                                                           |
| `TAIGA_API_URL`, `TAIGA_USERNAME`, `TAIGA_PASSWORD`         | Opcional, solo para el MCP de Taiga de los agentes                                                                   |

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

Con la CLI de Ionic instalada también se puede usar `ionic serve` (puerto 8100). El frontend necesita un backend en `http://localhost:5000`. Por ahora ese backend es `backend-falso`.

## Backend falso (mock del chat)

La primera vez tarda unos minutos porque construye la imagen de Flask e instala las dependencias. Cuando veas estos mensajes todo está corriendo:

```
flask  | * Running on http://0.0.0.0:5000
n8n    | Editor is now accessible via: http://localhost:5678
qdrant | Qdrant gRPC listening on 6334
```

Verificá que los servicios estén activos:

- **Flask** → http://localhost:5000 (usuario: `admin@gmail.com` / contraseña: `admin123`)
- **N8n** → http://localhost:5678 (usuario: `admin` / contraseña: `admin123`)
- **Qdrant** → http://localhost:6333/dashboard

---

## Configurar n8n

### 1. Importar el workflow

1. Abrí http://localhost:5678
2. Iniciá sesión con `admin` / `admin123` (o cualquier credencial personal)
3. En el menú: **Workflows → Import from file**
4. Seleccioná el archivo `chatbot_unlp_v8.2json`(ultima version) de la carpeta `n8n/workflows/`

### 2. Verificar las URLs de los tools

Los tools `buscar_en_documentos` y `consultar_documentos_disponibles` ya apuntan al servicio Flask por nombre de contenedor. Verificá que las URLs sean:

```javascript
url: "http://flask:5000/document/api/search";
url: "http://flask:5000/document/api/list";
```

> Dentro de Docker los servicios se comunican por nombre (`flask`, `qdrant`, `n8n`) en lugar de por IP.

### 3. Activar el workflow

Hacé click en el toggle de arriba a la derecha del workflow para activarlo.

---

## Cargar documentos académicos

1. Abrí http://localhost:5000 en el navegador
2. Iniciá sesión con tu usuario
3. Ir a **Documentos → Nuevo documento**
4. Subí un PDF (programa de materia, reglamento, plan de estudios, etc.)
5. El sistema automáticamente:
   - Divide el PDF en chunks por secciones
   - Genera embeddings con `multilingual-e5-large` usando el prefijo `passage: `
   - Indexa los vectores en Qdrant

> **Importante**: si ya tenías documentos cargados de una versión anterior, eliminalos y volvelos a subir. Los embeddings viejos pueden ser incompatibles.

---

## Cómo funciona la búsqueda semántica

El modelo `multilingual-e5-large` requiere prefijos específicos para funcionar correctamente:

| Uso                   | Prefijo     |
| --------------------- | ----------- |
| Indexar documentos    | `passage: ` |
| Consultas de búsqueda | `query: `   |

Sin estos prefijos los vectores son incompatibles entre sí y la búsqueda devuelve resultados irrelevantes.

---

## Herramientas disponibles en el agente

| Tool                               | Descripción                                           |
| ---------------------------------- | ----------------------------------------------------- |
| `consultar_materias`               | Busca materias por nombre y devuelve su slug          |
| `consultar_detalle_materia`        | Horarios, inicio de cursada y programa de una materia |
| `consultar_horarios_aulas`         | Días, horarios y aulas asignadas                      |
| `consultar_cartelera_materia`      | Novedades, fechas de finales e inscripciones          |
| `consultar_calendario`             | Calendario académico oficial                          |
| `consultar_planes`                 | Planes de estudio y correlativas por carrera          |
| `consultar_novedades_general`      | Noticias generales de la facultad                     |
| `consultar_ocupacion_aula`         | Disponibilidad de un aula específica                  |
| `buscar_en_documentos`             | Búsqueda semántica en PDFs cargados                   |
| `consultar_documentos_disponibles` | Lista los PDFs indexados con sus IDs                  |

---

## Comandos útiles

```bash
cd backend-falso
poetry install
poetry run python app.py   # http://localhost:5000
```

| Endpoint                            | Respuesta                                                                                                     |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `GET /api/v1/list-faqs`             | `[{ "id", "pregunta" }]`                                                                                      |
| `POST /api/v1/ask-faq` `{ "id" }`   | `{ "response" }` (500 si el id no existe)                                                                     |
| `POST /api/v1/chat` `{ "message" }` | `{ "response": "usted dijo: …" }`. Si el mensaje empieza con `delay`, tarda 10 s, útil para probar el timeout |

Usa el mismo puerto que `backend-flask`, así que no pueden correr a la vez.

## Sistema completo con Docker

```bash
docker compose up --build                  # flask, postgres, n8n, qdrant
docker compose --profile llm up -d         # opcional: Ollama y descarga de modelos
```

La primera vez hay que crear las tablas y el superadministrador:

```bash
docker compose exec flask flask --app app.py reset-db
```

Este comando **borra y recrea** la base: solo para desarrollo.

# Cargar ejemplos de prueba a la BD

docker exec -it flask python -m src.core.test_carga_db

# Ver logs de un servicio específico

docker compose logs flask
docker compose logs n8n
docker compose logs qdrant

| Servicio           | URL                             | Acceso                                                 |
| ------------------ | ------------------------------- | ------------------------------------------------------ |
| Backoffice (Flask) | http://localhost:5000           | `admin@gmail.com` / `admin123` (creado por `reset-db`) |
| n8n                | http://localhost:5678           | Cuenta local de n8n                                    |
| Qdrant             | http://localhost:6333/dashboard | —                                                      |

### Configurar n8n

1. Importar `n8n/workflows/chatbot_unlp v9.1.json` (**Workflows → Import from file**).
2. Cargar las credenciales del modelo: Groq, Gemini u Ollama (`http://host.docker.internal:11434`).
3. Revisar las URLs de los tools. Dentro de Docker se usan nombres de servicio, no `localhost`:
   - `buscar_en_documentos` → `http://flask:5000/document/api/search`
   - `consultar_documentos_disponibles` → `http://flask:5000/document/api/list`
   - El nodo "HTTP Request" apunta a una URL de ngrok vieja: reemplazarla o desconectarlo.
4. El nodo "Simple Memory" tiene `contextWindowLength: 0`, o sea que no conserva contexto. Ajustarlo si se quiere que el agente recuerde la conversación.
5. Activar el workflow.

Herramientas del agente: `consultar_materias`, `consultar_detalle_materia`, `consultar_horarios_aulas`, `consultar_cartelera_materia`, `consultar_calendario`, `consultar_planes`, `consultar_novedades_general`, `consultar_ocupacion_aula`, `consultar_aulas`, `buscar_en_documentos` y `consultar_documentos_disponibles`.

### Cargar documentos

En el backoffice, **Documentos → Nuevo documento**. Los PDF se dividen por secciones y se generan embeddings con el prefijo `passage: ` (las consultas usan `query: `), que se indexan en la colección `docs` de Qdrant. Si cambia el modelo de embeddings, hay que borrar los documentos y volver a subirlos: los vectores viejos son incompatibles.

### Probar el chat contra el backend real

```bash
curl -X POST localhost:5000/api/chat -H 'content-type: application/json' -d '{"message":"¿Cuándo es la inscripción a cursadas?"}'
```

### Comandos útiles

```bash
docker compose up -d                       # en segundo plano
docker compose logs -f flask               # logs de un servicio
docker compose up --build flask            # reconstruir Flask tras cambios
docker compose down                        # parar todo
docker compose --profile llm down          # parar Ollama
```

---

## Integración con Taiga (MCP)

Los agentes de código leen el backlog de Taiga con el servidor MCP `taiga` (`pytaiga-mcp` v2.1.0). El servidor corre con docker compose, en el servicio `taiga-mcp` del perfil `mcp`. La política de permisos y sus motivos están en [`context/decisiones.md`](context/decisiones.md) (D-001).

- **Qué puede hacer el agente:** leer historias, tareas, issues, épicas, sprints y wiki; crear historias, tareas, issues, épicas y páginas de wiki (de a una, con la etiqueta `agente`); añadir comentarios.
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
2. Clasifica las herramientas nuevas según D-001 y actualiza `.claude/settings.json` y la tabla de D-001.
3. Cambia la versión fijada en `docker-compose.yml` (`build: …#vX.Y.Z`), reconstruye y repite la verificación.

---

## Solución de problemas

| Síntoma                                                                | Causa probable                                                                                    |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Flask no conecta con Qdrant o n8n con Flask                            | Se usó `localhost` dentro de Docker: usar `http://qdrant:6333` y `http://flask:5000`              |
| Error `SQLITE_CORRUPT` en n8n                                          | Base de n8n corrupta: borrar `n8n/data/database.sqlite`, reiniciar y reimportar el workflow       |
| Resultados de búsqueda duplicados                                      | El documento se indexó más de una vez: eliminarlo desde el backoffice y volver a subirlo          |
| Resultados poco relevantes                                             | Documentos indexados sin los prefijos actuales o con otro modelo de embeddings: volver a subirlos |
| El frontend muestra "Servicio de la facultad fuera de servicio"        | No hay backend en `localhost:5000`, o el backend no responde con CORS                             |
| `/mcp` muestra `taiga` desconectado                                    | No se construyó la imagen (`--profile mcp build`) o Docker no está corriendo                      |
| Error de autenticación del MCP                                         | Credenciales incorrectas en `.env`, o la cuenta del agente aún no aceptó la invitación            |
| "Permission denied" de Taiga al crear                                  | El usuario del agente no tiene el rol "Agente" o al rol le falta el permiso _añadir_              |
| Claude Code pide confirmación para una herramienta `taiga` desconocida | Una versión nueva del MCP agregó herramientas: clasificarlas según D-001 antes de aprobarlas      |
