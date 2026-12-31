"""Migraciones de la base (context/specs/backend-migraciones.md).

Cada test corre en la transacción de test_isolation, que también revierte el DDL.
"""

import shutil

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import func, inspect, select, text

from src.core import migrations
from src.core.auth.user import User
from src.core.conversation.conversation import Conversacion
from src.core.conversation.response_state import EstadoRespuesta
from src.core.database import Base


def alembic_config():
    return Config(str(migrations.ALEMBIC_INI))


HEAD = ScriptDirectory.from_config(alembic_config()).get_current_head()

# Lo que PostgreSQL tiene realmente, incluidos los CHECK, que Alembic no compara.
SCHEMA_QUERIES = {
    "columnas": """
        SELECT table_name, column_name, data_type, udt_name, character_maximum_length,
               is_nullable, column_default, is_identity, identity_generation
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name <> 'alembic_version'""",
    "restricciones": """
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
        FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace AND conrelid <> 0
          AND conrelid::regclass::text <> 'alembic_version'""",
    "índices": """
        SELECT tablename, indexname, indexdef FROM pg_indexes
        WHERE schemaname = 'public' AND tablename <> 'alembic_version'""",
    "enumerados": """
        SELECT t.typname, e.enumlabel, e.enumsortorder
        FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid""",
}


def schema(session):
    return {name: {tuple(row) for row in session.execute(text(query))}
            for name, query in SCHEMA_QUERIES.items()}


def version(session):
    if not inspect(session.connection()).has_table("alembic_version"):
        return None
    return session.scalar(text("SELECT version_num FROM alembic_version"))


def run(app, name="migrate-db"):
    return app.test_cli_runner().invoke(args=[name])


def build_unversioned(session, revision):
    """Deja la base como las anteriores a Alembic: el esquema de esa revisión, sin versión.

    Sale de las revisiones y no de los modelos, que cambian con las siguientes.
    """
    connection = session.connection()
    Base.metadata.drop_all(connection)
    config = alembic_config()
    config.attributes["connection"] = connection
    command.upgrade(config, revision)
    session.execute(text("DROP TABLE alembic_version"))
    session.execute(text("INSERT INTO estados_respuesta (nombre) VALUES ('OK')"))
    session.execute(text("INSERT INTO conversaciones (titulo) VALUES ('Existente')"))
    session.execute(text(
        "INSERT INTO mensajes (conversacion_id, autor, contenido, estado_respuesta_id) "
        "SELECT c.id, 'BOT', 'En marzo.', e.id FROM conversaciones c, estados_respuesta e"))
    if revision == "0002":
        session.execute(text(
            "INSERT INTO faqs (pregunta, respuesta, orden, estado, origen, fecha_creacion, fecha_actualizacion) "
            "VALUES ('¿Cuándo?', 'En marzo.', 1, 'PUBLICADA', 'MANUAL', now(), now())"))
        session.execute(text(
            "INSERT INTO faq_consultas (mensaje_id, faq_id) SELECT m.id, f.id FROM mensajes m, faqs f"))
    session.commit()


def rows(session, revision):
    queries = ["SELECT id, titulo, fecha_creacion FROM conversaciones",
               "SELECT id, conversacion_id, contenido, estado_respuesta_id, fecha_hora FROM mensajes"]
    if revision == "0002":
        queries += ["SELECT id, pregunta, respuesta, estado FROM faqs",
                    "SELECT mensaje_id, faq_id FROM faq_consultas"]
    found = [session.execute(text(query)).all() for query in queries]
    assert all(found)
    return found


def test_empty_database_gets_the_schema_of_the_models(app, session):
    # Si falla tras cambiar un modelo, falta su revisión en migrations/versions/.
    from_models = schema(session)
    Base.metadata.drop_all(session.connection())
    session.commit()

    result = run(app)

    assert result.exit_code == 0, result.output
    assert version(session) == HEAD
    from_migrations = schema(session)
    for part, expected in from_models.items():
        assert from_migrations[part] == expected, part


@pytest.mark.parametrize("revision", ["0001", "0002"])
def test_unversioned_database_is_updated_and_keeps_its_data(app, session, revision):
    # 0001: sin las tablas de preguntas frecuentes. 0002: con ellas.
    from_models = schema(session)
    build_unversioned(session, revision)
    before = rows(session, revision)

    result = run(app)

    assert result.exit_code == 0, result.output
    assert version(session) == HEAD
    assert schema(session) == from_models
    assert rows(session, revision) == before


@pytest.mark.parametrize("change, missing", [
    ("DROP TABLE system_config", "system_config"),
    ("DROP TABLE faq_consultas", "faq_consultas"),
    ("ALTER TABLE faqs DROP COLUMN fecha_eliminacion", "faqs.fecha_eliminacion"),
])
def test_incomplete_database_is_rejected_without_changes(app, session, change, missing):
    build_unversioned(session, "0002")
    session.execute(text(change))
    session.commit()
    before = schema(session)

    result = run(app)

    assert result.exit_code != 0
    assert missing in result.output
    assert version(session) is None
    assert schema(session) == before


def test_database_migrated_by_another_branch_is_rejected(app, session):
    build_unversioned(session, "0002")
    assert run(app).exit_code == 0
    session.execute(text("UPDATE alembic_version SET version_num = 'otra'"))
    session.commit()

    result = run(app)

    assert result.exit_code != 0
    assert "revisión otra" in result.output
    assert version(session) == "otra"


def test_running_again_changes_nothing(app, session):
    build_unversioned(session, "0002")
    assert run(app).exit_code == 0
    before, schema_before = rows(session, "0002"), schema(session)

    result = run(app)

    assert result.exit_code == 0, result.output
    assert version(session) == HEAD
    assert rows(session, "0002") == before
    assert schema(session) == schema_before


def test_failed_revision_leaves_no_changes(app, session, monkeypatch, tmp_path):
    build_unversioned(session, "0002")
    # Una copia de las migraciones, con una revisión que falla después de crear una tabla.
    source = migrations.ALEMBIC_INI.parent
    shutil.copy(source / "alembic.ini", tmp_path)
    shutil.copytree(source / "migrations", tmp_path / "migrations",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "migrations/versions/9999_falla.py").write_text(
        "from alembic import op\n"
        f"revision, down_revision = '9999', '{HEAD}'\n"
        "def upgrade():\n"
        "    op.execute('CREATE TABLE a_medias (id int)')\n"
        "    op.execute('SELECT * FROM tabla_inexistente')\n",
        encoding="utf-8",
    )
    assert run(app).exit_code == 0
    monkeypatch.setattr(migrations, "ALEMBIC_INI", tmp_path / "alembic.ini")

    result = run(app)

    assert result.exit_code != 0
    assert "tabla_inexistente" in str(result.exception)
    assert version(session) == HEAD
    assert not inspect(session.connection()).has_table("a_medias")


@pytest.mark.parametrize("versioned", [False, True])
def test_reset_db_recreates_seeds_and_records_the_version(app, session, versioned):
    expected = schema(session)
    build_unversioned(session, "0002")
    if versioned:
        assert run(app).exit_code == 0

    result = run(app, "reset-db")

    assert result.exit_code == 0, result.output
    assert version(session) == HEAD
    assert schema(session) == expected
    assert session.scalar(select(func.count()).select_from(Conversacion)) == 0
    assert set(session.scalars(select(EstadoRespuesta.nombre))) == {"OK", "TIMEOUT", "SIN_INFO", "ERROR_API"}
    assert session.scalars(select(User.system_admin)).all() == [True]
