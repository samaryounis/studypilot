"""Who may use the app, managed on the Admin page

Before this, the list lived in the ALLOWED_EMAILS setting, so adding a friend
meant changing the server's settings and restarting it. Site admins still come
from a setting (ADMIN_EMAILS); everyone else is a row here.

Revision ID: 0008
Revises: 0007

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "allowed_users",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("added_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["added_by"],
            ["profiles.id"],
            name=op.f("fk_allowed_users_added_by_profiles"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("email", name=op.f("pk_allowed_users")),
    )
    op.execute("ALTER TABLE allowed_users ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("allowed_users")
