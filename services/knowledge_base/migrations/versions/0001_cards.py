import sqlalchemy as sa
from alembic import op

revision = "0001_kb"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cards",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        schema="knowledge",
    )


def downgrade() -> None:
    op.drop_table("cards", schema="knowledge")
