"""Separate provenance/chunk indexes; no changes to M2."""

import sqlalchemy as sa
from alembic import op

revision = "0002_chunks"
down_revision = "0001_kb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "origins",
        sa.Column("key", sa.String(80), primary_key=True),
        sa.Column("card_id", sa.String(80), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        schema="knowledge",
    )
    op.create_index("ix_knowledge_origins_card_id", "origins", ["card_id"], schema="knowledge")
    op.create_table(
        "chunks",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("card_id", sa.String(80), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        schema="knowledge",
    )
    op.create_index("ix_knowledge_chunks_card_id", "chunks", ["card_id"], schema="knowledge")


def downgrade() -> None:
    op.drop_table("chunks", schema="knowledge")
    op.drop_table("origins", schema="knowledge")
