# AI Study Agent

Upload study materials, learn with a cited AI tutor. See `PROGRESS.md` for current status.

**Status:** Phase 1 (foundation) done. Phases 2–4 not started.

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

Browser E2E (Playwright, Linux script used during development): `e2e/phase1_e2e.py`.

## Notes
- Auth token is kept in `localStorage` for simplicity in local dev. Move to httpOnly cookies before any public deployment.
- Embedding dimension is 768 (nomic-embed-text), set by `EMBEDDING_DIM`.
