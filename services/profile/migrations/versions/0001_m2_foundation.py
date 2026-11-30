"""Accounts, profiles, ideas and immutable idea versions."""

import sqlalchemy as sa
from alembic import op

revision = "0001_m2"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "profiles",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("skills", sa.JSON(), nullable=False),
        sa.Column("hours_per_week", sa.Float(), nullable=False),
        sa.Column("weeks_available", sa.Integer(), nullable=False),
        sa.Column("team_size", sa.Integer(), nullable=False),
        sa.Column("compute", sa.String(16), nullable=False),
        sa.Column("goal", sa.String(24), nullable=False),
        sa.Column("interests", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("hours_per_week >= 0 AND hours_per_week <= 168", name="profile_hours"),
        sa.CheckConstraint("weeks_available BETWEEN 1 AND 104", name="profile_weeks"),
        sa.CheckConstraint("team_size BETWEEN 1 AND 100", name="profile_team"),
        sa.CheckConstraint("version >= 1", name="profile_version"),
        sa.CheckConstraint("compute IN ('laptop','free_gpu','paid')", name="profile_compute"),
        sa.CheckConstraint("goal IN ('startup','portfolio','course_project')", name="profile_goal"),
    )
    op.create_table(
        "ideas",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source IN ('own','generated')", name="idea_source"),
    )
    op.create_index("ix_ideas_user_id", "ideas", ["user_id"])
    op.create_table(
        "idea_versions",
        sa.Column(
            "idea_id", sa.Uuid(), sa.ForeignKey("ideas.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version >= 1", name="idea_version_positive"),
    )


def downgrade() -> None:
    op.drop_table("idea_versions")
    op.drop_index("ix_ideas_user_id", table_name="ideas")
    op.drop_table("ideas")
    op.drop_table("profiles")
    op.drop_table("users")
