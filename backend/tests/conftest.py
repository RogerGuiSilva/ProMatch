import os
import secrets
import sys
import tempfile
from pathlib import Path

# Garante que o pacote `app` seja importável ao rodar pytest a partir de backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Configura ambiente de teste ANTES de importar app.* (nunca usa promatch.db)
_tmp_dir = tempfile.TemporaryDirectory(prefix="promatch_test_", ignore_cleanup_errors=True)
_db_path = Path(_tmp_dir.name) / "test_promatch.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path.as_posix()}"
os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ["ENVIRONMENT"] = "testing"
os.environ["ALGORITHM"] = "HS256"
os.environ["DEMO_MODE"] = "false"
# Uma variável ausente permitiria ao Settings carregar a chave real do .env.
os.environ["ANTHROPIC_API_KEY"] = ""

import atexit
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, engine as app_engine, get_db
from app.main import app

atexit.register(app_engine.dispose)


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "isolated_test.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
