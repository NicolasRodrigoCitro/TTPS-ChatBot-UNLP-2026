# Migraciones de la base con Alembic

- **Estado:** terminada (sin probar: el arranque con un PostgreSQL recién creado)
- **Creada:** 2026-12-30T20:50-03:00 · **Actualizada:** 2026-12-31T16:54-03:00
- **Relacionado:** D-017 (paso 2), D-028, D-016.6, D-027, D-007 · `specs/faq.md`

## Objetivo

Cada cambio de esquema es un archivo versionado que se aplica solo al arrancar Flask, sin borrar datos. Una base que ya existe pasa a este esquema conservando todo su contenido.

## Contexto

- Al escribir la spec, el esquema salía de los modelos con `create_all`: `reset-db` (`src/core/database.py`) borraba, recreaba y sembraba; `create-faq-tables` agregaba las tablas de preguntas frecuentes y una columna. La base no registraba en qué versión está.
- Son 8 tablas: `users`, `documents`, `system_config`, `conversaciones`, `mensajes`, `estados_respuesta`, `faqs` y `faq_consultas`, más el tipo `user_role`.
- `flask-sqlalchemy-lite` no es compatible con Flask-Migrate: se usa Alembic directo (D-017).
- En Docker, `depends_on` no esperaba a que PostgreSQL aceptara conexiones. No se notaba, porque Flask no usaba la base al arrancar.

## Requisitos y reglas

- **Revisiones iniciales:** `0001`, las 6 tablas anteriores a las preguntas frecuentes; `0002`, `faqs` (con `fecha_eliminacion`) y `faq_consultas`. Se escriben con DDL explícito, sin importar los modelos, para que no cambien cuando ellos cambien.
- **Comando `flask --app app.py migrate-db`**, el que usa el arranque. Según la base:

  | Base | Qué hace |
  |---|---|
  | Con versión registrada | Aplica las revisiones que falten |
  | Vacía | Crea todo el esquema, sin datos |
  | Sin versión, con las 8 tablas y `faqs.fecha_eliminacion` | La marca en `0002`, sin tocar las tablas, y sigue |
  | Sin versión, con las 6 tablas y sin las de preguntas frecuentes | La marca en `0001`, y `0002` crea las que faltan |
  | Sin versión, en cualquier otro estado | Se detiene sin cambiar nada y dice qué falta |
  | Con una versión que el código no tiene (la migró otra rama) | Se detiene sin cambiar nada y lo dice |

- **Si una migración falla**, se revierte entera (PostgreSQL admite DDL en transacciones), el comando termina con error y Flask no arranca: es preferible a funcionar con un esquema a medias.
- **`reset-db`** sigue borrando, recreando y sembrando, pero crea el esquema con las migraciones, así que la base queda con su versión. Sigue siendo el paso inicial de una instalación nueva: crea el superadministrador y los estados de respuesta.
- **`create-faq-tables` se elimina:** lo reemplaza `0002`.
- **Nadie ejecuta migraciones destructivas por accidente:** `downgrade` de `0001` y `0002` no está implementado (borraría los datos) y da un error. Un error se corrige con una revisión nueva.
- **Regla de trabajo:** todo cambio de un modelo lleva su revisión en el mismo commit. Una revisión que ya está en `dev` no se edita.
- La URL de la base sale de la configuración de Flask, nunca de `alembic.ini` (RNF 03).

## Criterios de aceptación

- [x] **Dada** una base vacía, **cuando** se ejecuta `migrate-db`, **entonces** su esquema es igual al de los modelos: tablas, columnas, tipos, valores por defecto, índices, claves foráneas y restricciones `CHECK`.
- [x] **Dada** una base sin versión con las 8 tablas y datos, **cuando** se ejecuta, **entonces** queda en `0002` y los datos no cambian.
- [x] **Dada** una base sin versión, con las 6 tablas y datos, **cuando** se ejecuta, **entonces** se crean las de preguntas frecuentes, queda en `0002` y los datos no cambian.
- [x] **Dada** una base sin versión a la que le falta otra tabla, o con `faqs` sin `fecha_eliminacion`, **cuando** se ejecuta, **entonces** termina con error, dice qué falta y no cambia nada.
- [x] Ejecutarlo dos veces seguidas no cambia nada la segunda.
- [x] Una revisión que falla por la mitad no deja cambios ni avanza la versión.
- [x] Después de `reset-db`, la base está en la última versión, con el superadministrador y los 4 estados.
- [x] Un test falla si un modelo cambia sin su revisión, también si cambia un `CHECK` (que la comparación de Alembic no detecta).
- [x] Con Docker, `docker compose up --build` sobre la base actual arranca Flask, conserva los datos y `alembic current` muestra `0002`. (Lo ejecuta el usuario.)
- [ ] Con Docker y PostgreSQL recién creado, Flask espera a que acepte conexiones antes de migrar. (Lo ejecuta el usuario.)

## Diseño

- **Archivos:** `backend-flask/alembic.ini` y `backend-flask/migrations/` (`env.py`, `versions/`). `env.py` usa `create_app()`, `Base.metadata` y el motor de `db`; los tests le pasan su propia conexión.
- **`migrate-db`** va en `src/core/migrations.py`: detecta el estado de la base, la marca si corresponde y llama a `upgrade head`. `reset-db` usa el mismo módulo.
- **Arranque:** el `CMD` de la imagen ejecuta `migrate-db` y después `app.py`. Va ahí y no en `create_app()`, porque el recargador de Flask importa la app dos veces y los tests también la crean.
- **Compose:** `healthcheck` de `postgres` con `pg_isready`, y `flask` espera `service_healthy`.
- **Dependencia nueva:** `alembic`, en las principales (la imagen instala solo esas).
- **Tests:** los demás siguen creando el esquema con `create_all`, que es más rápido; un test garantiza que las migraciones dan lo mismo.
- **Cambios respecto de D-017:** dos revisiones iniciales en lugar de una, y marcado automático en lugar de `alembic stamp head` a mano. Con una sola revisión, una base sin preguntas frecuentes se marcaría como completa sin tener esas tablas. Con el marcado a mano, Flask no arrancaría hasta que cada integrante lo hiciera.
- **Descartado:**
  - Flask-Migrate: necesita Flask-SQLAlchemy.
  - Migrar a mano en cada actualización: es fácil olvidarlo, y el error aparece después, al usar el sistema.
  - Sembrar el superadministrador en una migración: dejaría la contraseña fija en el historial (US #20).

## Tareas

- [x] Dependencia, `alembic.ini`, `env.py` y revisiones `0001` y `0002`.
- [x] `migrate-db`, `reset-db` sobre las migraciones, y eliminar `create-faq-tables` con sus 3 tests.
- [x] Tests: los criterios que no dependen de Docker, contra el PostgreSQL efímero.
- [x] `dockerfile` y `docker-compose.yml`.
- [x] Documentación: `README.md`, `backend-flask/README.md`, `AGENTS.md`, `context/estado.md`, `specs/faq.md` y D-017; decisión nueva D-028.
- [x] Revisión con el subagente `reviewer`.
- [x] El usuario: copia de seguridad de su base y prueba con Docker.

## Fuera de alcance

- Pasar `faq_consultas` a una columna `mensaje.faq_id` (opcional en D-017): lo actual funciona y obligaría a mover datos.
- Despliegue unificado (D-017, paso 3), incluida la creación automática del superadministrador.
- Cambiar los modelos, aunque tengan detalles por mejorar.

## Decisiones abiertas

Ninguna. Pedro aprobó el 2026-12-31 marcar automáticamente las bases existentes y mantener `reset-db` como paso inicial (D-028).

## Cierre

- **`pytest`:** 242 pasan. `tests/test_migrations.py` tiene 11 y reemplaza los 3 de `create-faq-tables`. El test del esquema falla, como debe, al cambiar en un modelo un `CHECK` o el largo de una columna.
- **Con los comandos reales, en un PostgreSQL temporal:** una base creada con `create_all` y con datos da el mismo `pg_dump` antes y después de `migrate-db`, y su esquema es igual al de una base nueva. Con una base incompleta, el comando de arranque de la imagen no inicia Flask.
- **Revisión (`reviewer`):** sin riesgo de perder datos. Se corrigieron los tests, que habrían fallado con la primera migración nueva aunque fuera correcta (comprobado con una `0003` simulada), y el error poco claro con una base migrada desde otra rama. Queda sin tratar un caso improbable: si alguien borra las tablas a mano y deja el tipo `user_role`, `0001` falla sin cambiar nada; se resuelve borrando ese tipo.
- **Con Docker, sobre la base real** (2026-12-31, Pedro): la imagen se construye, los logs muestran la revisión `0002`, `alembic current` da `0002 (head)`, `alembic check` no encuentra diferencias y los datos siguen en el backoffice.
- **Sin verificar:** el arranque con un PostgreSQL recién creado, que requiere una instalación vacía. Queda para el despliegue unificado (D-017, paso 3).
