"""Explicit migrations; tests may supply their own isolated connection."""

from alembic import context
from sqlalchemy import Connection, create_engine

from services.profile.config import Settings
from services.profile.models import Base

config = context.config


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        url=Settings.from_env().database_url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
elif (existing := config.attributes.get("connection")) is not None:
    migrate(existing)
else:
    engine = create_engine(Settings.from_env().database_url, pool_pre_ping=True)
    with engine.connect() as connection:
        migrate(connection)
