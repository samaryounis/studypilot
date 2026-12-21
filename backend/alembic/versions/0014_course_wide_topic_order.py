"""Topic order across the whole course

order_index used to count within a file; the admin can now reorder the
roadmap across files, so it counts across the course (0, 1, 2…), starting
from the old order: files oldest first, then their topics.

Revision ID: 0014
Revises: 0013

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE topics AS t SET order_index = s.position
        FROM (
            SELECT topics.id, row_number() OVER (
                PARTITION BY topics.course_id
                ORDER BY materials.created_at, topics.order_index
            ) - 1 AS position
            FROM topics JOIN materials ON materials.id = topics.material_id
        ) AS s
        WHERE t.id = s.id
        """
    )
    op.drop_index("ix_topics_material_order", table_name="topics")
    op.create_index("ix_topics_course_order", "topics", ["course_id", "order_index"])
    op.create_index("ix_topics_material_id", "topics", ["material_id"])


def downgrade() -> None:
    op.drop_index("ix_topics_material_id", table_name="topics")
    op.drop_index("ix_topics_course_order", table_name="topics")
    op.create_index("ix_topics_material_order", "topics", ["material_id", "order_index"])
