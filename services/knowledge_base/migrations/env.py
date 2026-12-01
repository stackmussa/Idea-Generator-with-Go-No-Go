import os

from alembic import context
from sqlalchemy import URL, create_engine, text

from services.knowledge_base.repository import Base
from services.knowledge_base import ingest  # noqa: F401 -- register chunk/provenance models
from services.knowledge_base import classifications  # noqa: F401 -- register derived M7 labels

url = URL.create(
    "postgresql+psycopg",
    host=os.getenv("POSTGRES_HOST", "postgres"),
    port=int(os.getenv("POSTGRES_PORT", "5432")),
    username=os.getenv("POSTGRES_USER", "idea_app"),
    password=os.environ["POSTGRES_PASSWORD"],
    database=os.getenv("POSTGRES_DB", "idea_validator"),
)
engine = create_engine(url)
with engine.connect() as connection:
    connection.execute(text("CREATE SCHEMA IF NOT EXISTS knowledge"))
    connection.commit()
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        version_table_schema="knowledge",
        include_schemas=True,
    )
    with context.begin_transaction():
        context.run_migrations()
