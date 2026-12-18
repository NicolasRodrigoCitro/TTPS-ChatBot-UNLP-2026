"""Configuración de pytest: base de datos PostgreSQL aislada para los tests.

Dos modos:
- Sin TEST_DATABASE_URL (por defecto): se crea un clúster PostgreSQL efímero con los
  binarios locales (initdb y pg_ctl) en un directorio temporal, escuchando solo en
  127.0.0.1. Se destruye al terminar la sesión. No necesita Docker ni datos previos.
- Con TEST_DATABASE_URL: se usa esa base (por ejemplo, una base `chatbot_test` en el
  contenedor `postgres` de docker compose). Sus tablas se borran y se recrean, así que
  el nombre de la base debe contener "test".

Cada test corre dentro de una transacción que se revierte al terminar (test_isolation).

Importante: `src` no se importa a nivel de módulo, porque la configuración de la app
lee TEST_DATABASE_URL al importarse y aquí se define antes, en pytest_configure.
"""

import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

_cluster: dict = {}


def _find_pg_binary(name: str) -> str | None:
    """Busca un binario de PostgreSQL en PG_BIN o en el PATH."""
    pg_bin = os.getenv("PG_BIN")
    if pg_bin and (Path(pg_bin) / name).exists():
        return str(Path(pg_bin) / name)
    return shutil.which(name)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_ephemeral_cluster() -> str:
    initdb, pg_ctl = _find_pg_binary("initdb"), _find_pg_binary("pg_ctl")
    if not initdb or not pg_ctl:
        pytest.exit(
            "No se encontraron initdb y pg_ctl. Instala PostgreSQL, indica su carpeta "
            "bin en PG_BIN o define TEST_DATABASE_URL (ver backend-flask/README.md).",
            returncode=4,
        )

    workdir = Path(tempfile.mkdtemp(prefix="pytest-pg-"))
    data_dir = workdir / "data"
    port = _free_port()
    subprocess.run(
        [initdb, "-D", str(data_dir), "-U", "postgres", "--auth=trust", "-E", "UTF8",
         "--no-instructions"],
        check=True, capture_output=True,
    )
    options = (f"-c listen_addresses=127.0.0.1 -p {port} -c unix_socket_directories='' "
               "-c fsync=off -c synchronous_commit=off -c full_page_writes=off")
    result = subprocess.run(
        [pg_ctl, "-D", str(data_dir), "-o", options, "-l", str(workdir / "postgres.log"),
         "-w", "start"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        log = (workdir / "postgres.log").read_text(errors="replace")[-2000:]
        shutil.rmtree(workdir, ignore_errors=True)
        pytest.exit(f"No se pudo iniciar PostgreSQL efímero:\n{log}", returncode=4)

    _cluster.update(pg_ctl=pg_ctl, data_dir=data_dir, workdir=workdir)
    # La base `postgres` del clúster efímero es descartable.
    return f"postgresql+psycopg2://postgres@127.0.0.1:{port}/postgres"


def _check_external_url(url: str) -> None:
    """Evita que los tests borren una base que no sea de pruebas."""
    database = make_url(url).database or ""
    if "test" not in database.lower():
        pytest.exit(
            f"TEST_DATABASE_URL apunta a la base '{database}', cuyo nombre no contiene "
            "'test'. Los tests borran sus tablas: usa una base exclusiva de pruebas.",
            returncode=4,
        )
    if url == os.getenv("DATABASE_URL"):
        pytest.exit("TEST_DATABASE_URL no puede ser la misma que DATABASE_URL.", returncode=4)


def pytest_configure(config):
    load_dotenv()
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        _check_external_url(url)
    else:
        os.environ["TEST_DATABASE_URL"] = _start_ephemeral_cluster()


def pytest_unconfigure(config):
    if _cluster:
        subprocess.run(
            [_cluster["pg_ctl"], "-D", str(_cluster["data_dir"]), "-m", "immediate", "stop"],
            capture_output=True,
        )
        shutil.rmtree(_cluster["workdir"], ignore_errors=True)
        _cluster.clear()


@pytest.fixture(scope="session")
def app():
    """App Flask en modo testing, con el esquema creado desde cero."""
    from src import create_app
    from src.core.database import Base, db

    app = create_app("testing")
    with app.app_context():
        engine = db.get_engine()
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    yield app
    with app.app_context():
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def _isolated_db(request):
    """Da a cada test su propio contexto de app y revierte todo lo que escriba en la base."""
    if "app" not in request.fixturenames:
        yield
        return
    app = request.getfixturevalue("app")  # el esquema tiene que existir antes de aislar
    from src.core.database import db

    # La sesión de db vive en el contexto de app: uno nuevo por test, dentro del aislamiento.
    with db.test_isolation(), app.app_context():
        yield


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def session(app):
    from src.core.database import db

    return db.session
