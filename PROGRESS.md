# PROGRESS.md — AI Study Agent

_Last updated: 2026-12-04_

## Current status

**Phase 1 — Foundation: COMPLETE and verified** (in the Linux dev sandbox; see "Not verified" below)
**Next milestone:** Phase 2 — Knowledge engine (upload, extraction, chunking, Ollama embeddings, pgvector retrieval)

## Completed work

### Phase 1
- Backend (FastAPI): config via env, SQLAlchemy 2 + psycopg3, Alembic, health endpoints (`/health`, `/health/db`), auth (`/api/auth/register`, `/login`, `/me`) with bcrypt + JWT, validation, CORS
- Schema (migration `0001`): users, subjects, chapters, topics, documents, document_chunks (pgvector `vector(768)`), chat_sessions, chat_messages — UUID PKs, timestamps, FKs, indexes
- Frontend (Next.js 16, React 19, TS, Tailwind 4): landing, register, login, protected dashboard, sidebar (Dashboard, My Library, AI Tutor, Exam Preparation, Focus Mode, Progress), responsive layout, API client, auth context
- Library, Tutor, Exam Prep, Focus, Progress pages are labelled placeholders ("Not built yet — Phase N"); no fake features
- `docker-compose.yml` (pgvector/pgvector:pg16), README, `.gitignore`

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

## Errors and fixes
| Issue | Resolution |
|---|---|
| ESLint `set-state-in-effect` in auth context | Restructured to set state in promise callbacks |
| E2E "wrong password" check failed once | Test bug: Next.js has a hidden `role=alert` announcer; selector now scoped to `form [role=alert]` |
| `alembic init` put files in wrong place | Moved `script.py.mako`, rewrote `env.py` |

## Tests (all REAL, none mocked; no LLM involved yet)
| Test | Result |
|---|---|
| Backend pytest: 8 tests (health, db+pgvector, register/me, hashing, duplicate email, login, validation, unauthenticated rejection) against real PostgreSQL 16 + pgvector 0.6.0 via real Alembic migrations | 8 passed |
| Alembic upgrade → downgrade base → upgrade | OK |
| Live uvicorn: `/health`, `/health/db`, `/me` without token = 401, register, CORS preflight | OK |
| Frontend: `tsc --noEmit`, `eslint`, `next build` | Clean |
| Browser E2E (Playwright/Chromium): auth redirect, register, dashboard shows DB+pgvector connected, 6 nav links, session persists, logout, wrong password error, login, mobile menu, no page errors | 10/10 passed |

## Not verified
- `docker-compose.yml` was NOT run (no Docker in the dev sandbox). Sandbox used a native PostgreSQL 16 install instead. Image tag `pgvector/pgvector:pg16` is standard but untested here.
- Nothing has been run on Windows 11 or from the D: drive. Setup commands in README are Windows-flavoured but untested on Windows.
- Ollama not available; no LLM or embedding code exists yet.

## Phase checklist
- [x] Phase 1 — Foundation
- [ ] Phase 2 — Knowledge engine
- [ ] Phase 3 — RAG personal tutor
- [ ] Phase 4 — Multi-agent + visualisation

## Next steps
1. You: run the README steps on your PC and tell me any errors (especially Docker and Windows paths).
2. Phase 2: upload + validation, PDF/DOCX extraction, chunking, Ollama embeddings, pgvector + HNSW index, user-isolated retrieval, retry flow.
3. Phase 2 needs Ollama to test embeddings for real; if unavailable in my sandbox, embedding tests will be mocked and labelled as such.
