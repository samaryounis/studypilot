"""A quiz can cover several files

material_ids lists every file a quiz covers; material_id stays for one-file
quizzes (and older ones). Existing quizzes get their one file copied over.

Revision ID: 0009
Revises: 0008

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "quizzes",
        sa.Column(
            "material_ids",
            postgresql.ARRAY(postgresql.UUID(as_uuid=True)),
            server_default="{}",
            nullable=False,
        ),
    )
    op.execute(
        "UPDATE quizzes SET material_ids = ARRAY[material_id] WHERE material_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("quizzes", "material_ids")
