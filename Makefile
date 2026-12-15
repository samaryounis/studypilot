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
