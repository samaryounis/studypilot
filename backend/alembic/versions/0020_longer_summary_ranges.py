"""Group summaries can also cover a week, two weeks or a month

Revision ID: 0020
Revises: 0019
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_chat_summaries_days"), "chat_summaries", type_="check")
    op.create_check_constraint(
        op.f("ck_chat_summaries_days"), "chat_summaries", "days IN (1, 2, 3, 7, 14, 30)"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_chat_summaries_days"), "chat_summaries", type_="check")
    op.execute("DELETE FROM chat_summaries WHERE days > 3")
    op.create_check_constraint(
        op.f("ck_chat_summaries_days"), "chat_summaries", "days BETWEEN 1 AND 3"
    )
