# StudyPilot

A personal study platform: upload course slides, ask questions answered **only**
from those slides (with slide/page citations), and take graded quizzes.

- Spec: `docs/spec.md` · Plan: `docs/plan.md` · MVP scope: `docs/mvp-scope.md`
- Original PDFs: `docs/source/`

## Status

| Phase | What | State |
|---|---|---|
| 0 | Skeleton: config, DB, migrations, tests, `/health`, `/me` | done |
| 1 | Ingestion and search (upload → chunks → embeddings → hybrid search) | done (fake embeddings) |
| 2 | Grounded Q&A with citations and "not in the materials" | next |
| 3 | Quiz generation, grading, scores | |
| 4 | Minimal UI: upload, chat, quiz pages | |

The MVP runs in **single-user mode**: every request acts as the user set by
`DEV_USER_ID`. Every personal table still has `user_id`, so real sign-in can
replace `api/deps.get_current_user` later without changing anything else.

### Embeddings are fake for now

`EMBEDDING_PROVIDER=fake` uses `HashingEmbedder`: words are hashed into a
768-number vector, so "meaning" search only matches shared words (no synonyms,
no Arabic↔English). Keyword search is real. Swapping in a real embedding model
later needs no other code change, then re-embedding the chunks.

## Try it

With the server running (`make dev`), open http://localhost:8000/docs and:

1. `POST /api/v1/courses` with `{"name": "Databases"}`.
2. `POST /api/v1/courses/{id}/materials` and choose a PDF or PPTX.
3. Poll `GET /api/v1/materials/{id}/status` until `ready`.
4. `POST /api/v1/search` with `{"query": "3NF"}`.

## Setup (local)

Needs Python 3.12, [uv](https://docs.astral.sh/uv/), and PostgreSQL 16 with the
`pgvector` extension.

1. Create two databases, one for development and one the tests can wipe:
   `studypilot` and `studypilot_test`.
2. `cd backend && cp .env.example .env`, then fill in `DATABASE_URL` and `TEST_DATABASE_URL`.
3. `uv sync` installs the dependencies.
4. `make migrate` creates the tables.
5. `make test` should pass.
6. `make dev`, then open http://localhost:8000/docs.

## Layout

```
backend/app/
  core/          settings, errors, clock, shared types
  ingestion/     validate → parse (PDF/PPTX) → clean → chunk → pipeline
  ai/            embeddings, rag/ (RRF fusion, hybrid retriever)
  jobs/          background work (ingestion runner)
  db/            SQLAlchemy base, sessions, models (tables)
  repositories/  the only place that talks SQL
  services/      use cases; container.py wires them per request
  api/           HTTP routers (call one service method each)
backend/alembic/ migrations
backend/tests/   unit/ (pure logic) and api/ (through HTTP, real Postgres)
```

Dependencies only point downward: `api → services → repositories → db`.
