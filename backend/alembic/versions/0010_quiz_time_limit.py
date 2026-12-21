"""Optional time limit for a quiz

time_limit_sec is what the student chose; deadline_at is when the quiz ends,
moved later when they add extra time. Both are empty for untimed quizzes.

Revision ID: 0010
Revises: 0009

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quizzes", sa.Column("time_limit_sec", sa.Integer(), nullable=True))
    op.add_column("quizzes", sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("quizzes", "deadline_at")
    op.drop_column("quizzes", "time_limit_sec")
