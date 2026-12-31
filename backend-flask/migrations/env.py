"""Entorno de Alembic: usa los modelos y la conexión de la app Flask."""

from alembic import context


def _run(connection):
    from src.core.database import Base

    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("El modo sin conexión (--sql) no está configurado.")

# src/core/migrations.py pasa su conexión, dentro de su propia transacción.
_connection = context.config.attributes.get("connection")
if _connection is not None:
    _run(_connection)
else:
    # Uso directo de la herramienta: alembic current, alembic revision…
    from src import create_app
    from src.core.database import db

    with create_app().app_context(), db.get_engine().connect() as _connection:
        _run(_connection)
