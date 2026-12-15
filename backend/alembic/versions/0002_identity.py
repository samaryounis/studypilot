"""Identity: profiles (courses and members come in Phase 1).

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("display_name", sa.String(80), nullable=False),
        sa.Column("avatar_url", sa.String(500)),
        sa.Column("timezone", sa.String(64), server_default="Africa/Cairo", nullable=False),
        sa.Column("language", sa.String(2), server_default="en", nullable=False),
        sa.Column("daily_goal_minutes", sa.Integer, server_default="60", nullable=False),
        sa.Column(
            "notification_prefs",
            postgresql.JSONB,
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("can_create_course", sa.Boolean, server_default=sa.false(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("language IN ('en', 'ar')", name="ck_profiles_language"),
        sa.CheckConstraint(
            "daily_goal_minutes BETWEEN 0 AND 1440", name="ck_profiles_daily_goal_minutes"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_profiles"),
    )


def downgrade() -> None:
    op.drop_table("profiles")
