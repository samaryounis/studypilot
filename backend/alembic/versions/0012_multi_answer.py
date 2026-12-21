"""Multiple-answer questions ("select all that apply")

A question of type multi has several right options (correct_indexes); its
attempts keep every option ticked (selected_indexes).

Revision ID: 0012
Revises: 0011

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "questions", sa.Column("correct_indexes", postgresql.ARRAY(sa.Integer()), nullable=True)
    )
    op.add_column(
        "attempts", sa.Column("selected_indexes", postgresql.ARRAY(sa.Integer()), nullable=True)
    )
    op.drop_constraint(op.f("ck_questions_type"), "questions", type_="check")
    op.create_check_constraint(
        op.f("ck_questions_type"), "questions", "type IN ('mcq', 'short', 'true_false', 'multi')"
    )


def downgrade() -> None:
    op.execute("DELETE FROM questions WHERE type = 'multi'")
    op.drop_constraint(op.f("ck_questions_type"), "questions", type_="check")
    op.create_check_constraint(
        op.f("ck_questions_type"), "questions", "type IN ('mcq', 'short', 'true_false')"
    )
    op.drop_column("attempts", "selected_indexes")
    op.drop_column("questions", "correct_indexes")
