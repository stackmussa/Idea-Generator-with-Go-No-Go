"""Collect/snapshot/restore through M5, committing each successful source."""

import argparse
import asyncio
import json
import os
from collections import Counter
from pathlib import Path

import httpx
from sqlalchemy import URL, create_engine, select
from sqlalchemy.orm import Session

from jobs.ingestion.connectors import Connector, Tools
from services.knowledge_base.ingest import ingest
from services.knowledge_base.repository import Card
from services.knowledge_base.retrieval import HybridIndex
from shared.evidence import IdeaCard


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source", choices=["all", "hackernews", "github", "stackexchange"], default="all"
    )
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--snapshot", type=Path, default=Path("data/local/cards.jsonl"))
    parser.add_argument("--restore", action="store_true")
    parser.add_argument("--minimum-cards", type=int, default=0)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1250:
        parser.error("limit must be 1..1250 per source")
    url = URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "idea_app"),
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "idea_validator"),
    )
    engine = create_engine(url, connect_args={"connect_timeout": 3})
    failures: list[str] = []
    async with httpx.AsyncClient(
        base_url=os.getenv("TOOL_SERVICE_URL", "http://tool-live:8000"), timeout=30, trust_env=False
    ) as client:
        connectors = Connector(Tools(client))
        sources = (
            [args.source] if args.source != "all" else ["hackernews", "github", "stackexchange"]
        )
        if args.restore:
            with Session(engine) as db:
                cards = [
                    IdeaCard.model_validate_json(line)
                    for line in args.snapshot.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                print(json.dumps(ingest(db, cards)), flush=True)
                db.commit()
        else:
            for source in sources:
                try:
                    cards = await getattr(connectors, source)(args.limit)
                    with Session(engine) as db:
                        report = ingest(db, cards)
                        db.commit()
                    print(
                        json.dumps({"source": source, "fetched": len(cards), **report}), flush=True
                    )
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    failures.append(source)
                    print(json.dumps({"source": source, "status": "failed"}), flush=True)
        with Session(engine) as db:
            corpus = [
                IdeaCard.model_validate(row.payload)
                for row in db.scalars(select(Card))
                if not row.payload.get("synthetic", False)
            ]
        args.snapshot.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.snapshot.with_suffix(".partial")
        temporary.write_text("".join(c.model_dump_json() + "\n" for c in corpus), encoding="utf-8")
        temporary.replace(args.snapshot)
        if corpus:
            with httpx.Client(
                base_url=os.getenv("VECTOR_STORE_URL", "http://qdrant:6333"),
                timeout=60,
                trust_env=False,
            ) as vectors:
                HybridIndex(corpus).publish(vectors)
        summary = {
            "corpus": len(corpus),
            "sources": dict(Counter(c.source for c in corpus)),
            "failed_sources": failures,
        }
        args.snapshot.with_suffix(".manifest.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        print(json.dumps(summary), flush=True)
    engine.dispose()
    if failures or (
        args.minimum_cards
        and (len(corpus) < args.minimum_cards or len({c.source for c in corpus}) < 3)
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
