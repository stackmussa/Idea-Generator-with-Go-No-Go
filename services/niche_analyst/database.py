import os

from sqlalchemy import URL, Engine, create_engine


def create_database() -> Engine:
    url = URL.create(
        "postgresql+psycopg",
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        username=os.getenv("POSTGRES_USER", "idea_app"),
        password=os.environ["POSTGRES_PASSWORD"],
        database=os.getenv("POSTGRES_DB", "idea_validator"),
    )
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
