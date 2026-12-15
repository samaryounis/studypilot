# Short commands. Run from the repo root.
.PHONY: dev test lint format migrate

dev:        ## Run the API with auto-reload on http://localhost:8000 (docs at /docs)
	cd backend && uv run uvicorn --factory app.main:create_app --reload --port 8000

test:       ## Run all backend tests
	cd backend && uv run pytest -q

lint:       ## Check style and common mistakes
	cd backend && uv run ruff check . && uv run ruff format --check .

format:     ## Auto-fix style
	cd backend && uv run ruff check --fix . && uv run ruff format .

migrate:    ## Apply database migrations
	cd backend && uv run alembic upgrade head

# Web app (web/). Needs Node 22 and pnpm.
.PHONY: web web-test web-e2e api-types

web:        ## Run the web app on http://localhost:3000 (start `make dev` too)
	cd web && pnpm dev

web-test:   ## Type-check and run the web unit tests
	cd web && pnpm typecheck && pnpm test

web-e2e:    ## Browser test of upload → ask → citation → quiz (both servers running)
	cd web && pnpm e2e

api-types:  ## Regenerate web/src/lib/api/schema.d.ts after changing the API
	cd web && pnpm gen:api
