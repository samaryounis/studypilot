"""several group chats per student: each chat has a name, and a summary
says how many chats it read

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-22 03:19:56.041304
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_imports",
        sa.Column("name", sa.String(length=120), server_default="", nullable=False),
    )
    op.add_column(
        "chat_summaries",
        sa.Column("chat_count", sa.Integer(), server_default="1", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("chat_summaries", "chat_count")
    op.drop_column("chat_imports", "name")
