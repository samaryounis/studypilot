"""Print the API's OpenAPI document as JSON.

The web app generates its TypeScript types from this file (pnpm gen:api), so
the frontend and backend cannot drift apart silently. No database is needed:
building the schema never opens a connection."""

import json
import sys

from app.core.config import Settings
from app.main import create_app


def main() -> None:
    settings = Settings(database_url="postgresql+asyncpg://unused/unused")
    json.dump(create_app(settings).openapi(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
