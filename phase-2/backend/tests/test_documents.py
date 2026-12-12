from pathlib import Path

from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Document, DocumentChunk
from tests.conftest import auth_header
from tests.helpers import make_blank_pdf, make_docx, make_pdf

OS_PDF = make_pdf(["Process scheduling: round robin gives every process a fixed time slice.",
                   "Deadlock requires mutual exclusion, hold and wait, no preemption and circular wait."])
DB_PDF = make_pdf(["Normalisation removes redundancy. Third normal form removes transitive dependencies."])


def tok(register_user, email="a@example.com"):
    return register_user(email=email)["access_token"]


def get_doc(client, token, doc_id):
    return client.get(f"/api/documents/{doc_id}", headers=auth_header(token))


def test_upload_pdf_processes_and_stores_chunks_with_pages(client, register_user, upload):
    t = tok(register_user)
    r = upload(t, "os.pdf", OS_PDF)
    assert r.status_code == 202, r.text
    doc = get_doc(client, t, r.json()["id"]).json()
    assert doc["status"] == "completed" and doc["page_count"] == 2 and doc["error_message"] is None
    with SessionLocal() as db:
        chunks = db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == doc["id"]).order_by(DocumentChunk.chunk_index)).all()
        assert [c.page_number for c in chunks] == [1, 2]
        assert all(c.embedding is not None and len(c.embedding) == 768 for c in chunks)


def test_upload_docx_processes_without_page_numbers(client, register_user, upload):
    t = tok(register_user)
    r = upload(t, "notes.docx", make_docx([("Networks", "TCP provides reliable delivery.")]))
    assert r.status_code == 202
    assert get_doc(client, t, r.json()["id"]).json()["status"] == "completed"
    with SessionLocal() as db:
        c = db.scalar(select(DocumentChunk))
        assert c.page_number is None and c.heading == "Networks"


def test_upload_validation(client, register_user, upload, monkeypatch):
    t = tok(register_user)
    assert upload(t, "x.txt", b"hello").status_code == 415
    assert upload(t, "fake.pdf", b"this is not a pdf").status_code == 400
    assert upload(t, "fake.docx", b"not a zip at all").status_code == 400
    assert upload(t, "empty.pdf", b"").status_code == 400
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(t, "big.pdf", OS_PDF).status_code == 413
    with SessionLocal() as db:  # rejected uploads leave no rows
        assert db.scalar(select(func.count()).select_from(Document)) == 0
    leftovers = [p for p in Path(get_settings().upload_dir).rglob("*") if p.is_file()]
    assert leftovers == []  # ...and no orphaned files


def test_path_traversal_filename_is_neutralised(client, register_user, upload):
    t = tok(register_user)
    r = upload(t, "../../etc/evil.pdf", OS_PDF)
    assert r.status_code == 202 and r.json()["filename"] == "evil.pdf"
    with SessionLocal() as db:
        path = Path(db.scalar(select(Document.storage_path)))
    assert Path(get_settings().upload_dir).resolve() in path.resolve().parents


def test_duplicate_upload_rejected_but_other_user_may_upload_same_file(client, register_user, upload):
    a, b = tok(register_user, "a@example.com"), tok(register_user, "b@example.com")
    assert upload(a, "os.pdf", OS_PDF).status_code == 202
    assert upload(a, "renamed.pdf", OS_PDF).status_code == 409
    assert upload(b, "os.pdf", OS_PDF).status_code == 202


def test_scanned_pdf_fails_with_clear_message(client, register_user, upload):
    t = tok(register_user)
    doc = get_doc(client, t, upload(t, "scan.pdf", make_blank_pdf()).json()["id"]).json()
    assert doc["status"] == "failed" and "No extractable text" in doc["error_message"]


def test_embedding_failure_marks_failed_then_retry_succeeds(client, register_user, upload, fake_embedder):
    t = tok(register_user)
    fake_embedder.fail = True
    doc = upload(t, "os.pdf", OS_PDF).json()
    after = get_doc(client, t, doc["id"]).json()
    assert after["status"] == "failed" and "Ollama" in after["error_message"]
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0  # no partial chunks

    fake_embedder.fail = False
    r = client.post(f"/api/documents/{doc['id']}/retry", headers=auth_header(t))
    assert r.status_code == 202
    final = get_doc(client, t, doc["id"]).json()
    assert final["status"] == "completed" and final["error_message"] is None
    # retrying a completed document is refused
    assert client.post(f"/api/documents/{doc['id']}/retry", headers=auth_header(t)).status_code == 409


def test_delete_removes_document_chunks_and_file(client, register_user, upload):
    t = tok(register_user)
    doc = upload(t, "os.pdf", OS_PDF).json()
    with SessionLocal() as db:
        path = Path(db.scalar(select(Document.storage_path)))
    assert path.exists()
    assert client.delete(f"/api/documents/{doc['id']}", headers=auth_header(t)).status_code == 204
    assert not path.exists()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0
    assert get_doc(client, t, doc["id"]).status_code == 404


def test_subjects_and_document_assignment(client, register_user, upload):
    t = tok(register_user)
    s = client.post("/api/subjects", headers=auth_header(t), json={"name": "Operating Systems"})
    assert s.status_code == 201
    assert client.post("/api/subjects", headers=auth_header(t), json={"name": "Operating Systems"}).status_code == 409
    assert client.post("/api/subjects", headers=auth_header(t), json={"name": "  "}).status_code == 422
    sid = s.json()["id"]
    upload(t, "os.pdf", OS_PDF, subject_id=sid)
    upload(t, "db.pdf", DB_PDF)
    assert len(client.get("/api/documents", headers=auth_header(t)).json()) == 2
    assert len(client.get(f"/api/documents?subject_id={sid}", headers=auth_header(t)).json()) == 1
    assert client.delete(f"/api/subjects/{sid}", headers=auth_header(t)).status_code == 204
    assert len(client.get("/api/documents", headers=auth_header(t)).json()) == 2  # docs survive


def test_endpoints_require_auth(client):
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/subjects").status_code == 401
    assert client.post("/api/search", json={"query": "x"}).status_code == 401
    assert client.post("/api/documents", files={"file": ("a.pdf", b"x")}).status_code == 401
