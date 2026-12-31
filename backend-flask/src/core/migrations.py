"""Aplica las migraciones de Alembic (context/specs/backend-migraciones.md)."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

# Tablas de una base creada antes de Alembic. No dependen de los modelos, que pueden cambiar.
INITIAL_TABLES = {
    "users", "documents", "system_config", "conversaciones", "mensajes", "estados_respuesta",
}
FAQ_TABLES = {"faqs", "faq_consultas"}


class UnknownSchemaError(RuntimeError):
    """La base no corresponde a ninguna versión que este código conozca."""


def migrate(connection) -> str:
    """Lleva la base a la última revisión y devuelve cuál es.

    Usa la transacción de quien llama: si algo falla, no queda ningún cambio.
    """
    config = Config(str(ALEMBIC_INI))
    config.attributes["connection"] = connection
    current = set(MigrationContext.configure(connection).get_current_heads())
    unknown = current - {script.revision for script in ScriptDirectory.from_config(config).walk_revisions()}
    if unknown:
        raise UnknownSchemaError(
            f"La base está en la revisión {', '.join(sorted(unknown))}, que este código no tiene: "
            "probablemente se migró desde otra rama. No se modificó. Usa el código de esa rama."
        )
    if not current:
        revision = _existing_revision(connection)
        if revision:
            command.stamp(config, revision)
    command.upgrade(config, "head")
    return ", ".join(MigrationContext.configure(connection).get_current_heads())


def _existing_revision(connection) -> str | None:
    """Revisión que corresponde a una base sin versión; None si está vacía."""
    inspector = inspect(connection)
    present = set(inspector.get_table_names()) & (INITIAL_TABLES | FAQ_TABLES)
    if not present:
        return None

    expected = INITIAL_TABLES | (FAQ_TABLES if present & FAQ_TABLES else set())
    missing = expected - present
    if missing:
        raise UnknownSchemaError(
            "La base existe, pero está incompleta y no se modificó. "
            f"Faltan las tablas: {', '.join(sorted(missing))}."
        )
    if not present & FAQ_TABLES:
        return "0001"
    if "fecha_eliminacion" not in {column["name"] for column in inspector.get_columns("faqs")}:
        raise UnknownSchemaError(
            "La base existe, pero está incompleta y no se modificó. Falta la columna "
            "faqs.fecha_eliminacion. Para agregarla sin perder datos: "
            "ALTER TABLE faqs ADD COLUMN fecha_eliminacion TIMESTAMP;"
        )
    return "0002"
