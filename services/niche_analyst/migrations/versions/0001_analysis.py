import sqlalchemy as sa
from typing import Any
from alembic import op

revision = "0001_m7"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = "niche_analysis"
    op.create_table(
        "analyses",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        schema=schema,
    )
    tables: list[tuple[str, list[sa.Column[Any]]]] = [
        (
            "niches",
            [
                sa.Column("name", sa.String(200), nullable=False),
                sa.Column("size", sa.Integer(), nullable=False),
                sa.Column("trend_slope", sa.Float(), nullable=False),
            ],
        ),
        ("memberships", [sa.Column("card_id", sa.String(80), primary_key=True)]),
        (
            "monthly_stats",
            [
                sa.Column("month", sa.String(7), primary_key=True),
                sa.Column("publications", sa.Integer(), nullable=False),
                sa.Column("sources", sa.JSON(), nullable=False),
            ],
        ),
    ]
    for name, extra in tables:
        op.create_table(
            name,
            sa.Column(
                "analysis_id",
                sa.String(80),
                sa.ForeignKey("niche_analysis.analyses.id"),
                primary_key=True,
            ),
            sa.Column("niche_id", sa.String(40), primary_key=True),
            *extra,
            schema=schema,
        )
    op.create_index(
        "ix_niche_analysis_memberships_card_id", "memberships", ["card_id"], schema=schema
    )


def downgrade() -> None:
    for name in ["monthly_stats", "memberships", "niches", "analyses"]:
        op.drop_table(name, schema="niche_analysis")
