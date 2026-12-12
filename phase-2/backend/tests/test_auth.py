from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import User
from tests.conftest import auth_header


def test_register_and_me(client, register_user):
    data = register_user()
    assert data["user"]["email"] == "a@example.com"
    r = client.get("/api/auth/me", headers=auth_header(data["access_token"]))
    assert r.status_code == 200 and r.json()["email"] == "a@example.com"
    assert "hashed_password" not in r.json()


def test_password_is_hashed_in_db(register_user):
    register_user()
    with SessionLocal() as db:
        u = db.scalar(select(User))
        assert u.hashed_password != "password123"
        assert u.hashed_password.startswith("$2")


def test_duplicate_email_rejected_case_insensitive(client, register_user):
    register_user(email="a@example.com")
    r = client.post("/api/auth/register", json={"email": "A@Example.com", "password": "password123", "full_name": "X"})
    assert r.status_code == 409


def test_login_success_and_failure(client, register_user):
    register_user()
    ok = client.post("/api/auth/login", json={"email": "a@example.com", "password": "password123"})
    assert ok.status_code == 200 and ok.json()["access_token"]
    bad = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrongpass"})
    assert bad.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "no@example.com", "password": "password123"})
    assert unknown.status_code == 401


def test_validation_errors(client):
    assert client.post("/api/auth/register", json={"email": "bad", "password": "password123", "full_name": "A"}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "a@b.co", "password": "short", "full_name": "A"}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "a@b.co", "password": "password123", "full_name": "   "}).status_code == 422


def test_protected_endpoint_rejects_unauthenticated(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=auth_header("not.a.token")).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
