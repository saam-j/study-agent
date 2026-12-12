import uuid

from tests.conftest import auth_header
from tests.helpers import make_pdf

OS_PDF = make_pdf(["Process scheduling: round robin gives every process a fixed time slice.",
                   "Deadlock requires mutual exclusion, hold and wait, no preemption and circular wait."])
DB_PDF = make_pdf(["Normalisation removes redundancy. Third normal form removes transitive dependencies."])
NET_PDF = make_pdf(["TCP provides reliable ordered delivery using acknowledgements and retransmission."])


def tok(register_user, email):
    return register_user(email=email)["access_token"]


def search(client, token, query, **extra):
    r = client.post("/api/search", headers=auth_header(token), json={"query": query, **extra})
    assert r.status_code == 200, r.text
    return r.json()["results"]


def test_search_returns_relevant_chunk_with_source_and_page(client, register_user, upload):
    t = tok(register_user, "a@example.com")
    upload(t, "os.pdf", OS_PDF); upload(t, "db.pdf", DB_PDF); upload(t, "net.pdf", NET_PDF)
    res = search(client, t, "what conditions cause a deadlock")
    top = res[0]
    assert top["document_name"] == "os.pdf" and top["page_number"] == 2
    assert "circular wait" in top["content"]
    assert search(client, t, "third normal form")[0]["document_name"] == "db.pdf"
    assert search(client, t, "TCP retransmission")[0]["document_name"] == "net.pdf"


def test_search_filters_by_document_and_subject(client, register_user, upload):
    t = tok(register_user, "a@example.com")
    sid = client.post("/api/subjects", headers=auth_header(t), json={"name": "Databases"}).json()["id"]
    upload(t, "os.pdf", OS_PDF)
    db_doc = upload(t, "db.pdf", DB_PDF, subject_id=sid).json()
    only_db = search(client, t, "scheduling deadlock normal form", subject_id=sid)
    assert {r["document_name"] for r in only_db} == {"db.pdf"}
    only_doc = search(client, t, "scheduling", document_id=db_doc["id"])
    assert {r["document_id"] for r in only_doc} == {db_doc["id"]}
    assert search(client, t, "scheduling", subject_id=str(uuid.uuid4())) == []


def test_user_cannot_retrieve_another_users_documents(client, register_user, upload):
    a, b = tok(register_user, "a@example.com"), tok(register_user, "b@example.com")
    doc = upload(a, "os.pdf", OS_PDF).json()
    # B searches for A's exact content, with and without targeting A's document id
    assert search(client, b, "round robin time slice deadlock") == []
    assert search(client, b, "round robin", document_id=doc["id"]) == []
    # B cannot read, delete or retry A's document; response is 404 (existence not leaked)
    assert client.get(f"/api/documents/{doc['id']}", headers=auth_header(b)).status_code == 404
    assert client.delete(f"/api/documents/{doc['id']}", headers=auth_header(b)).status_code == 404
    assert client.post(f"/api/documents/{doc['id']}/retry", headers=auth_header(b)).status_code == 404
    assert client.get("/api/documents", headers=auth_header(b)).json() == []
    # B cannot attach an upload to A's subject
    sid = client.post("/api/subjects", headers=auth_header(a), json={"name": "Mine"}).json()["id"]
    assert upload(b, "db.pdf", DB_PDF, subject_id=sid).status_code == 404
    assert client.get("/api/subjects", headers=auth_header(b)).json() == []
    # A is unaffected
    assert search(client, a, "round robin")[0]["document_id"] == doc["id"]


def test_failed_or_pending_documents_are_never_retrieved(client, register_user, upload, fake_embedder):
    t = tok(register_user, "a@example.com")
    fake_embedder.fail = True
    upload(t, "os.pdf", OS_PDF)
    fake_embedder.fail = False
    assert search(client, t, "round robin") == []


def test_keyword_search_finds_exact_term_in_hybrid_mode(client, register_user, upload):
    t = tok(register_user, "a@example.com")
    upload(t, "os.pdf", OS_PDF)
    res = search(client, t, "preemption")
    assert res and "preemption" in res[0]["content"]


def test_search_when_embedding_service_down_returns_503(client, register_user, fake_embedder):
    t = tok(register_user, "a@example.com")
    fake_embedder.fail = True
    r = client.post("/api/search", headers=auth_header(t), json={"query": "anything"})
    assert r.status_code == 503 and "Ollama" in r.json()["detail"]


def test_search_validation(client, register_user):
    t = tok(register_user, "a@example.com")
    for body in ({"query": ""}, {"query": "x", "top_k": 0}, {"query": "x", "top_k": 99}, {"query": "x", "subject_id": "nope"}):
        assert client.post("/api/search", headers=auth_header(t), json=body).status_code == 422
