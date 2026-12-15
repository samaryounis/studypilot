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
| 2 | Grounded Q&A with citations and "not in the materials" | done (fake LLM) |
| 3 | Quiz generation, grading, scores | done (fake LLM) |
| 4 | Minimal UI: upload, chat, quiz pages | next |

The MVP runs in **single-user mode**: every request acts as the user set by
`DEV_USER_ID`. Every personal table still has `user_id`, so real sign-in can
replace `api/deps.get_current_user` later without changing anything else.

### Embeddings and the LLM are fake for now

`EMBEDDING_PROVIDER=fake` uses `HashingEmbedder`: words are hashed into a
768-number vector, so "meaning" search only matches shared words (no synonyms,
no Arabic↔English). Keyword search is real. Swapping in a real embedding model
later needs no other code change, then re-embedding the chunks.

`LLM_PROVIDER=fake` uses `ExtractiveFakeLLM`: it quotes the first sentence of
the best-matching slide and cites it. It does not understand the question, so
it never says "not found" by itself; only the relevance gate does. Its quiz
questions are mechanical ("Which statement is from the slides about X?") and
it grades short answers by word overlap with the reference answer. A real model
(Gemini, via the same `LLMClient` interface) comes next.

## Try it

With the server running (`make dev`), open http://localhost:8000/docs and:

1. `POST /api/v1/courses` with `{"name": "Databases"}`.
2. `POST /api/v1/courses/{id}/materials` and choose a PDF or PPTX.
3. Poll `GET /api/v1/materials/{id}/status` until `ready`.
4. `POST /api/v1/search` with `{"query": "3NF"}`.
5. `POST /api/v1/ask` with `{"question": "What is 3NF?"}`.
6. `POST /api/v1/quizzes` with `{"material_id": "...", "page_from": 1, "page_to": 5}`,
   then `POST /api/v1/quizzes/{id}/answers` for each item and `POST .../finish`.

To measure answer quality on your own slides, write a golden set (see the
docstring in `backend/scripts/eval_golden_set.py`) and run it.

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
  domain/        pure rules, no I/O (scoring)
  ai/            llm, fake_llm, embeddings, prompts/*.md, guards,
                 generators/ (questions P5, grading P6),
                 rag/ (fusion, retriever + relevance gate, context, citations, answerer)
  jobs/          background work (ingestion runner)
  db/            SQLAlchemy base, sessions, models (tables)
  repositories/  the only place that talks SQL
  services/      use cases; container.py wires them per request
  api/           HTTP routers (call one service method each)
backend/alembic/ migrations
backend/tests/   unit/ (pure logic) and api/ (through HTTP, real Postgres)
```

Dependencies only point downward: `api → services → repositories → db`.
