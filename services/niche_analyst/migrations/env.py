from alembic import context
from sqlalchemy import text

from services.niche_analyst.database import create_database
from services.niche_analyst.storage import Base

engine = create_database()
with engine.connect() as connection:
    connection.execute(text("CREATE SCHEMA IF NOT EXISTS niche_analysis"))
    connection.commit()
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        version_table_schema="niche_analysis",
        include_schemas=True,
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
