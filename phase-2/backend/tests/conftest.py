import os
import shutil
import tempfile

_UPLOADS = tempfile.mkdtemp(prefix="study_uploads_")
os.environ["UPLOAD_DIR"] = _UPLOADS

# Must be set before the app is imported so settings pick up the test database.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://study:study@localhost:5432/study_agent_test"
)

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import engine
from app.main import app
from tests.helpers import FakeEmbedder


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")  # tests run against real Alembic migrations
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users CASCADE"))
    for child in os.scandir(_UPLOADS):  # keep the upload dir isolated between tests too
        shutil.rmtree(child.path, ignore_errors=True)


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch):
    """All tests use the MOCKED embedder unless they explicitly opt out (see test_ollama_real.py)."""
    emb = FakeEmbedder()
    monkeypatch.setattr("app.services.embeddings.get_embedding_provider", lambda: emb)
    return emb


@pytest.fixture(autouse=True, scope="session")
def _cleanup_uploads():
    yield
    shutil.rmtree(_UPLOADS, ignore_errors=True)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def register_user(client):
    def _register(email="a@example.com", password="password123", name="Alice"):
        r = client.post("/api/auth/register", json={"email": email, "password": password, "full_name": name})
        assert r.status_code == 201, r.text
        return r.json()
    return _register


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def upload(client):
    def _upload(token, filename, content, subject_id=None):
        data = {"subject_id": subject_id} if subject_id else {}
        return client.post("/api/documents", headers=auth_header(token), data=data,
                           files={"file": (filename, content, "application/octet-stream")})
    return _upload
