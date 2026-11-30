import sqlalchemy as sa
from alembic import op

revision = "0003_labels"
down_revision = "0002_chunks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "classifications",
        sa.Column("card_id", sa.String(80), primary_key=True),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("niches", sa.JSON(), nullable=False),
        schema="knowledge",
    )


def downgrade() -> None:
    op.drop_table("classifications", schema="knowledge")
