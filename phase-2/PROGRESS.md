# PROGRESS.md — AI Study Agent

_Last updated: 2026-12-11_

## Current status

**Phase 1 — Foundation: COMPLETE** (also confirmed running on the user's PC)
**Phase 2 — Knowledge engine: COMPLETE in sandbox; real Ollama embeddings NOT yet verified**
**Next milestone:** user runs Phase 2 on their PC (incl. real Ollama test), then Phase 3 — RAG personal tutor

## Completed work

### Phase 1
- Backend (FastAPI): config via env, SQLAlchemy 2 + psycopg3, Alembic, health endpoints (`/health`, `/health/db`), auth (`/api/auth/register`, `/login`, `/me`) with bcrypt + JWT, validation, CORS
- Schema (migration `0001`): users, subjects, chapters, topics, documents, document_chunks (pgvector `vector(768)`), chat_sessions, chat_messages — UUID PKs, timestamps, FKs, indexes
- Frontend (Next.js 16, React 19, TS, Tailwind 4): landing, register, login, protected dashboard, sidebar (Dashboard, My Library, AI Tutor, Exam Preparation, Focus Mode, Progress), responsive layout, API client, auth context
- Library, Tutor, Exam Prep, Focus, Progress pages are labelled placeholders ("Not built yet — Phase N"); no fake features
- `docker-compose.yml` (pgvector/pgvector:pg16), README, `.gitignore`

### Phase 2
- Upload (PDF/DOCX): extension + magic-byte + zip-structure validation, size cap, empty-file rejection, per-user SHA-256 duplicate detection, server-generated storage names (no path traversal), cleanup of rejected files
- Extraction: PyMuPDF per-page text with page numbers, TOC-based headings, metadata; python-docx headings/paragraphs/tables, no invented page numbers; scanned/blank and corrupt PDFs fail with clear messages
- Configurable sentence-aware chunking (default 650 tokens, 80 overlap, estimated at ~4 chars/token) preserving page + heading
- Embedding provider interface + Ollama implementation (batching, retries/backoff, dimension validation, missing-model message)
- Processing workflow as FastAPI background task: pending → processing → completed/failed, error stored, retry endpoint, no partial chunks on failure
- Retrieval: pgvector cosine search (HNSW index) + Postgres full-text keyword search fused with reciprocal rank fusion; user isolation enforced on chunk AND document; filters by subject/chapter/document
- API: subjects CRUD, documents upload/list/get/delete/retry, `/api/search`; migration `0002` (unique per-user content hash, HNSW + GIN indexes)
- Frontend My Library: subjects, multi-file upload, live status polling, retry/delete, subject filter, "test your library search" panel showing source + page

## Fixed decisions
Unchanged from the master prompt (Next.js/FastAPI/PostgreSQL+pgvector/Ollama qwen2.5:3b + nomic-embed-text/LangGraph/Mermaid).

## Decisions log
| Date | Decision | Reason |
|---|---|---|
| 2026-12-04 | One phase per session | Context limits; verify before building on top |
| 2026-12-04 | `user_id` denormalised onto `document_chunks`, `chat_messages`, chapters, topics | Enforce per-user isolation directly in retrieval queries |
| 2026-12-04 | Dependencies pinned in `backend/requirements.txt` | Reproducible installs |
| 2026-12-04 | Token stored in localStorage (dev) | Simplicity; revisit to httpOnly cookies before deployment |
| 2026-12-04 | psycopg 3 driver (`postgresql+psycopg://`) | Modern driver, works with pgvector adapter |
| 2026-12-04 | HNSW vector index deferred to Phase 2 | Add alongside real retrieval so it can be benchmarked |
| 2026-12-11 | Hybrid (vector + keyword) retrieval implemented with reciprocal rank fusion | Helps exact terms (e.g. "DFA"); done in SQL, low complexity |
| 2026-12-11 | Background processing via FastAPI BackgroundTasks, not a job queue | Sufficient for local use; revisit if long jobs block |
| 2026-12-11 | Token counts estimated (~4 chars/token) | Avoids a tokenizer dependency; fine for chunk sizing |
| 2026-12-11 | Missing/failed docs excluded from retrieval (status must be completed) | Never retrieve half-processed content |
| 2026-12-11 | Cross-user access returns 404 not 403 | Don't leak document existence |

## Errors and fixes
| Issue | Resolution |
|---|---|
| ESLint `set-state-in-effect` in auth context | Restructured to set state in promise callbacks |
| E2E "wrong password" check failed once | Test bug: Next.js has a hidden `role=alert` announcer; selector now scoped to `form [role=alert]` |
| `alembic init` put files in wrong place | Moved `script.py.mako`, rewrote `env.py` |
| Phase 2 test: leftover upload files between tests | Test fixture now clears the upload dir (not an app leak) |
| Library page lint error (setState in effect) | Load data inside effect via promise callbacks with cancel flag |
| `fitz` deprecation warning | Switched to `import pymupdf` |

## Tests
| Test | Result |
|---|---|
| Backend pytest: 8 tests (health, db+pgvector, register/me, hashing, duplicate email, login, validation, unauthenticated rejection) against real PostgreSQL 16 + pgvector 0.6.0 via real Alembic migrations | 8 passed |
| Alembic upgrade → downgrade base → upgrade | OK |
| Live uvicorn: `/health`, `/health/db`, `/me` without token = 401, register, CORS preflight | OK |
| Frontend: `tsc --noEmit`, `eslint`, `next build` | Clean |
| **Phase 2 backend (pytest, real Postgres/pgvector/Alembic, MOCKED embedder):** extraction (PDF pages/TOC headings, blank/corrupt PDF, DOCX headings), chunking (size, overlap, sentence boundaries, metadata), upload validation, processing, failure+retry, delete, subjects, auth, retrieval relevance, filters, hybrid keyword, user isolation | 31 new tests passed (39 total incl. Phase 1) |
| Isolation mutation check: removed the user filter from retrieval → isolation test failed; restored → passed | Confirms the test is meaningful |
| Ollama client against MOCKED HTTP transport: batching, order, dimension mismatch, retry then success, give-up, missing model | 5 passed (mocked) |
| **REAL Ollama test** (`tests/test_ollama_real.py`) | **SKIPPED — Ollama not available in sandbox. Not yet run anywhere.** |
| Phase 2 browser E2E (Playwright/Chromium, **STUB Ollama server**, not a real model): subject, PDF+DOCX upload→Completed, duplicate and wrong-type rejection, search cites file + page, embedding outage→Failed→Retry→Completed, subject filter, delete, second user isolated | 13/13 passed |
| Fresh-venv install from `requirements.txt` + full suite | 39 passed, 1 skipped |
| Browser E2E (Playwright/Chromium): auth redirect, register, dashboard shows DB+pgvector connected, 6 nav links, session persists, logout, wrong password error, login, mobile menu, no page errors | 10/10 passed |

## Not verified
- `docker-compose.yml` was NOT run (no Docker in the dev sandbox). Sandbox used a native PostgreSQL 16 install instead. Image tag `pgvector/pgvector:pg16` is standard but untested here.
- Nothing has been run on Windows 11 or from the D: drive. Setup commands in README are Windows-flavoured but untested on Windows.
- **Real Ollama embeddings never exercised.** All embedding behaviour in tests is a fake embedder or a stub server. Quality of retrieval with `nomic-embed-text` on real notes is unknown until run on the user's PC.
- Real-world PDFs (multi-column, tables, large files up to 25 MB) not tried; only generated test PDFs/DOCX.
- Chunk size/overlap defaults are untuned.
- OCR for scanned PDFs: not implemented (fails with a clear message).
- Chapters/topics have tables but no API/UI yet.

## Phase checklist
- [x] Phase 1 — Foundation
- [x] Phase 2 — Knowledge engine (pending real-Ollama verification)
- [ ] Phase 3 — RAG personal tutor
- [ ] Phase 4 — Multi-agent + visualisation

## Next steps
1. You: apply the Phase 2 zip (see README), `pip install -r requirements.txt`, `alembic upgrade head`, make sure Ollama has `nomic-embed-text`, then upload a real PDF/DOCX and try the library search.
2. You: run `pytest tests/test_ollama_real.py -v -rs` and report the result (and any retrieval quality problems on your real notes).
3. Phase 3: LLM service abstraction (Ollama chat), prompts, RAG chat with citations and honest "not in your notes" handling, Lecture/Socratic/Adaptive modes, persisted conversations, tutor UI.
