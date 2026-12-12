# AI Study Agent

Upload study materials, learn with a cited AI tutor. See `PROGRESS.md` for current status.

**Status:** Phases 1–2 done (foundation + knowledge engine). Phases 3–4 not started.

## Prerequisites (Windows 11)
- Python 3.12, Node.js 20+ (22 tested), Docker Desktop
- Ollama (needed from Phase 2): `ollama pull qwen2.5:3b` and `ollama pull nomic-embed-text`

## 1. Database
```powershell
docker compose up -d
```

## 2. Backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then set JWT_SECRET to a long random string
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
Health checks: http://localhost:8000/health and http://localhost:8000/health/db · API docs: http://localhost:8000/docs

## 2b. Ollama (required for document processing and search)
```powershell
ollama pull nomic-embed-text
ollama pull qwen2.5:3b      # used from Phase 3
ollama serve                # only if Ollama is not already running in the tray
```
If Ollama is not running, uploads still succeed but processing ends as **Failed** with a clear message; press **Retry** once Ollama is up.

## 3. Frontend
```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```
Open http://localhost:3000

## Tests
Backend tests need a separate database:
```powershell
docker exec -it study_agent_db psql -U study -d study_agent -c "CREATE DATABASE study_agent_test;"
cd backend
pytest
```
Set `TEST_DATABASE_URL` if your test DB URL differs. The tests run the real Alembic migrations (and drop the test DB's tables first).

**Real Ollama test:** `tests/test_ollama_real.py` is skipped automatically unless Ollama is running with `nomic-embed-text` pulled. Run it on your PC to confirm real embeddings:
```powershell
pytest tests/test_ollama_real.py -v -rs
```
All other embedding tests use a mocked/fake embedder.

Browser E2E scripts (Playwright, Linux, used during development): `e2e/phase1_e2e.py`, `e2e/phase2_e2e.py` (uses a stub Ollama server, not a real model).

## API (Phase 2)
`POST/GET /api/subjects`, `DELETE /api/subjects/{id}` · `POST /api/documents` (multipart `file`, optional `subject_id`), `GET /api/documents[?subject_id=]`, `GET/DELETE /api/documents/{id}`, `POST /api/documents/{id}/retry` · `POST /api/search` (`query`, optional `subject_id`/`chapter_id`/`document_id`, `top_k`). Interactive docs at `/docs`.

## Tuning (backend/.env)
`CHUNK_TARGET_TOKENS` (650), `CHUNK_OVERLAP_TOKENS` (80), `MAX_UPLOAD_MB` (25), `EMBEDDING_BATCH_SIZE` (16), `RETRIEVAL_TOP_K`, `HYBRID_SEARCH` (true). Changing chunk settings only affects documents processed afterwards.

## Notes
- Auth token is kept in `localStorage` for simplicity in local dev. Move to httpOnly cookies before any public deployment.
- Embedding dimension is 768 (nomic-embed-text), set by `EMBEDDING_DIM`.
