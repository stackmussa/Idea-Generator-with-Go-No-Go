"""Explicit synthetic demo seed; no website collection or ingest job."""

import os
from datetime import UTC, date, datetime

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session
from pydantic import HttpUrl

from services.knowledge_base.repository import PostgresCards
from shared.evidence import IdeaCard


def main() -> None:
    url = URL.create(
        "postgresql+psycopg",
        host=os.getenv("POSTGRES_HOST", "postgres"),
        username=os.getenv("POSTGRES_USER", "idea_app"),
        password=os.environ["POSTGRES_PASSWORD"],
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "idea_validator"),
    )
    engine = create_engine(url)
    with Session(engine) as session:
        PostgresCards(session).put(
            IdeaCard(
                id="demo_study",
                name="Synthetic study helper",
                summary="Synthetic Step 2 project demo",
                problem="Students need a study plan",
                customer="Students",
                niche_tags=["education"],
                source="synthetic-demo",
                url=HttpUrl("https://example.com/step2-demo"),
                published_at=date(2026, 1, 1),
                fetched_at=datetime.now(UTC),
                text="Synthetic study education project evidence; not market research.",
                synthetic=True,
            )
        )
        session.commit()
    engine.dispose()


if __name__ == "__main__":
    main()
