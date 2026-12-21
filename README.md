# StudyPilot

A personal study platform: upload course slides, ask questions answered **only**
from those slides (with slide/page citations), and take graded quizzes.

- Spec: `docs/spec.md` · Plan: `docs/plan.md` · MVP scope: `docs/mvp-scope.md`
- Original PDFs: `docs/source/`

## Status

| Phase | What | State |
|---|---|---|
| 0 | Skeleton: config, DB, migrations, tests, `/health`, `/me` | done |
| 1 | Ingestion and search (upload → chunks → embeddings → hybrid search) | done |
| 2 | Grounded Q&A with citations and "not in the materials" | done |
| 3 | Quiz generation, grading, scores | done |
| 4 | Minimal UI: upload, chat, quiz pages | done |
| + | Real AI: Gemini answers, questions, grading and embeddings | done |

Locally the app runs without sign-in (`AUTH_MODE=dev`: every request is
`DEV_USER_ID`). Deployed, it uses Supabase email sign-in, limited to
the admins (`ADMIN_EMAILS`) and the people they add on the Admin page, and stores files in Supabase Storage. See **[DEPLOY.md](DEPLOY.md)**.

### AI: Gemini, or offline fakes

With `LLM_PROVIDER=gemini` and `EMBEDDING_PROVIDER=gemini` (and a free
`GOOGLE_API_KEY` from https://aistudio.google.com), answers, quiz questions and
grading come from Gemini Flash-Lite, and search uses `gemini-embedding-001`
(Arabic and English in one space: an Arabic question finds English slides).
Answers come back in the language of the question.

On the Lecture 4 golden set (10 questions about the slides, 7 outside them,
2 of them in Arabic): **11/11 cited the right slide, 6/6 outside ones
refused**. The offline fakes scored 6/10 and 3/5.

Free-tier models are sometimes "experiencing high demand": each call tries
the role's model, then `LLM_FALLBACK_MODEL`, then shows a clear "busy, try
again" message. Switching `EMBEDDING_MODEL` re-embeds old files on the next
start, in the background, while they stay searchable by keyword.

`fake` providers need no key and no network (`HashingEmbedder` matches shared
words only; `ExtractiveFakeLLM` quotes the best slide). The tests always use
them.

## Try it

Start the API (`make dev`) and the web app (`make web`), then open
http://localhost:3000:

1. Create a course.
2. **Materials**: drop a PDF or PPTX and wait for "Ready".
3. **Ask**: ask about your slides. Each answer has chips (`p. 12`) that open
   the cited slide; questions your slides don't cover get an honest "not found".
4. **Quiz**: pick a file and a slide range, answer, read the feedback, see your score.

Or use the API directly at http://localhost:8000/docs:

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
2. `cd backend && cp .env.example .env`, then fill in `DATABASE_URL`,
   `TEST_DATABASE_URL` and `GOOGLE_API_KEY` (or set both providers to `fake`).
3. `uv sync` installs the dependencies.
4. `make migrate` creates the tables.
5. `make test` should pass.
6. `make dev`, then open http://localhost:8000/docs.

### Web app (local)

Needs Node 22 and [pnpm](https://pnpm.io).

1. `cd web && pnpm install`
2. `cp .env.example .env.local` (points the browser at the API on port 8000).
3. `make web`, then open http://localhost:3000.
4. `make web-test` runs type checks and unit tests; `make web-e2e` runs the
   browser test (both servers must be running, and Playwright needs Chromium:
   `pnpm exec playwright install chromium`).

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

web/src/
  app/           routes only: / (courses), /courses/[id]?tab=materials|ask|quiz,
                 /materials/[id]?page=N (slide text), /quizzes/[id]
  components/    ui/ (buttons, cards, fields), layout/, course/, chat/, viewer/, study/
  hooks/         React Query hooks; the only thing components use for data
  lib/api/       client.ts (the only fetch), one file per resource,
                 schema.d.ts generated from the backend's OpenAPI (make api-types)
  lib/           format.ts, citations.ts ([S1] → chip), queryKeys.ts
  stores/        chatStore (zustand): chat history kept while you move around
web/tests/       unit/ (vitest) and e2e/ (Playwright)
```

Dependencies only point downward: `api → services → repositories → db`, and in the
web app `pages → components → hooks → lib/api`.
