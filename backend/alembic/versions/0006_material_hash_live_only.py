"""A file's hash is unique only among files that aren't deleted

Deleting a material keeps its row (quizzes keep their history), so the old
unique constraint on (course_id, sha256) blocked uploading the same file
again after deleting it. A partial unique index applies the rule to live
files only.

Revision ID: 0006
Revises: 0005

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_materials_course_sha256", "materials", type_="unique")
    op.create_index(
        "uq_materials_course_sha256_live",
        "materials",
        ["course_id", "sha256"],
        unique=True,
        postgresql_where="deleted_at IS NULL",
    )


def downgrade() -> None:
    op.drop_index("uq_materials_course_sha256_live", table_name="materials")
    op.create_unique_constraint("uq_materials_course_sha256", "materials", ["course_id", "sha256"])
