import os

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
