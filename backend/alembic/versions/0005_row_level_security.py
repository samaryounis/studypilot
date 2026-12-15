"""Row Level Security on every table

Supabase publishes the public schema through its Data API, reachable with the
publishable key that the web app ships to every browser. With RLS on and no
policies, that API can read and write nothing. The backend connects as the
tables' owner, which RLS does not restrict, so the app works as before.
Every new table needs the same line (tests/api/test_security_rls.py checks).

Revision ID: 0005
Revises: 0004

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = [
    "alembic_version",
    "profiles",
    "courses",
    "course_members",
    "materials",
    "chunks",
    "questions",
    "quizzes",
    "quiz_items",
    "attempts",
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
