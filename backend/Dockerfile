# The API's production image (Render builds it from this file).
FROM python:3.12-slim

# uv installs the exact versions in uv.lock.
RUN pip install --no-cache-dir uv==0.11.32
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"

# Not root: if the app were ever compromised, it can't change its own code.
# Files are owned by root and only readable by "app" (no chown -R: that would
# copy every file into a second image layer).
RUN useradd --create-home app
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
USER app

# Migrations run on every start (they are idempotent), then one server
# process: background ingestion runs inside it, so no second worker.
CMD ["sh", "-c", "python -m app.wake && alembic upgrade head && uvicorn --factory app.main:create_app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
