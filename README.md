# Chatbot Académico - Facultad de Informática UNLP

Asistente conversacional para estudiantes de la Facultad de Informática de la UNLP. Responde consultas sobre materias, horarios, correlativas, planes de estudio y documentos académicos.

## Arquitectura

```
API → n8n (agente IA + tools) →   Flask Backend  → Qdrant (búsqueda semántica)
                                      ↓             ↓
                          APIs públicas UNLP   Documentos Academicos(Qdrant vectors)
```

- **n8n**: orquesta el agente de IA (Groq/Gemini) y las herramientas
- **Flask**: backend que procesa PDFs, genera embeddings y expone la API de búsqueda
- **Qdrant**: base de datos vectorial para búsqueda semántica en documentos
- **HuggingFace**: modelo `intfloat/multilingual-e5-large` para embeddings

---

## Estructura del proyecto

```
TTPS-chatbot/
  backend-flask/        ← código Flask
    src/
    app.py
    Dockerfile
    pyproject.toml
    poetry.lock
  n8n/
    data/               ← datos de n8n (generado al correr)
    qdrant_data/        ← datos de qdrant (generado al correr)
    workflows/          ← workflows exportados para importar en n8n
  docker-compose.yml    ← levanta todo el proyecto
  .env                  ← variables de entorno (no incluido en el repo)
  .env.example          ← plantilla de variables de entorno
```

---

## Requisitos

- [Docker](https://www.docker.com/products/docker-desktop) y Docker Compose
- Cuenta en [HuggingFace](https://huggingface.co/) (opcional, hay fallback local pero es más lento)

---

## Instalación con Docker (recomendado)

### 1. Clonar el repositorio

```bash
git clone <repo-url>
cd TTPS-chatbot
```

### 2. Configurar variables de entorno

Copiá el archivo de ejemplo y completá los valores:

```bash
cp .env.example .env
```

Editá el `.env` con tus credenciales:

```env
HUGGINGFACE_API_TOKEN=hf_xxxxxxxxxxxx   # Opcional, acelera los embeddings
SECRET_KEY=una-clave-secreta-cualquiera
DB_USER=postgres
DB_PASSWORD=postgres
DB_NAME=chatbot_db
```

### 3. Levantar todos los servicios

```bash
docker compose up --build
```

### 3.1 (Opcional) Levantar servicio Ollama para inferencia local
```bash
docker compose --profile llm up
```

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

### 2. Configurar credenciales

Dentro del workflow configurá una de estas opciones como modelo de IA:

- **Google Gemini API**: tu API key de Google AI Studio . Podes obtenerla aca: https://aistudio.google.com/api-keys
- **Groq API**: tu API key de Groq (modelo `llama-3.3-70b-versatile`)

### 3. Verificar las URLs de los tools

Los tools `buscar_en_documentos` y `consultar_documentos_disponibles` ya apuntan al servicio Flask por nombre de contenedor. Verificá que las URLs sean:

```javascript
url: "http://flask:5000/document/api/search";
url: "http://flask:5000/document/api/list";
```

> Dentro de Docker los servicios se comunican por nombre (`flask`, `qdrant`, `n8n`) en lugar de por IP.

### 4. Activar el workflow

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
# Levantar todo
docker compose up

# Levantar en segundo plano
docker compose up -d

# Resetear la base de datos de Flask / PostgreSQL
docker compose exec flask flask --app app.py reset-db

# Ver logs de un servicio específico
docker compose logs flask
docker compose logs n8n
docker compose logs qdrant

# Parar todos los servicios
docker compose down

# Parar servicio específico
docker compose down {servicio}

# Reconstruir la imagen de Flask (después de cambios en el código)
docker compose up --build flask

# Levantar servicio Ollama (desacoplado del resto del proyecto)
docker compose --profile llm up

# Bajar servicio Ollama
# Via perfil
docker compose --profile llm down
# Via referencia al servicio
docker compose down ollama
```

---

## Solución de problemas frecuentes

**Flask no conecta con Qdrant**
→ Verificá que `QDRANT_URL=http://qdrant:6333` esté en el `docker-compose.yml`. Dentro de Docker no usar `localhost`.

**N8n no conecta con Flask**
→ Las URLs de los tools deben usar `http://flask:5000`, no `localhost` ni la IP de la máquina.

**Error `SQLITE_CORRUPT` en n8n**
→ La base de datos de n8n se corrompió. Borrá el archivo y reiniciá:

```bash
rm n8n/data/database.sqlite
docker compose up
```

Luego reimportá el workflow desde `n8n/workflows/`.

**Resultados de búsqueda duplicados**
→ El documento fue indexado más de una vez. Eliminalo desde el panel de Flask y volvelo a subir.

**Resultados poco relevantes en la búsqueda**
→ Los documentos fueron indexados sin los prefijos correctos. Eliminá todos los documentos y volvelos a cargar con la versión actual del backend.
