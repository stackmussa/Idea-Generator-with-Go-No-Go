"""Repeatable small, hand-authored regression corpus with explicit synthetic labels."""

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from pydantic import HttpUrl

from services.knowledge_base.retrieval import HybridIndex
from shared.evidence import IdeaCard, SearchRequest


def evaluate() -> dict[str, Any]:
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    cards = []
    for item in cases:
        for suffix, text in [("", item["text"]), ("_negative", item["negative"])]:
            key = item["id"] + suffix
            cards.append(
                IdeaCard(
                    id=key,
                    name=key,
                    summary=text,
                    problem="fixture",
                    customer="fixture",
                    niche_tags=[],
                    source="evaluation-fixture",
                    url=HttpUrl(f"https://example.com/{key}"),
                    published_at=date(2026, 1, 1),
                    fetched_at=datetime.now(UTC),
                    text=text,
                    synthetic=True,
                )
            )
    index = HybridIndex(cards)
    metrics = {}
    for strategy in ["keyword", "vector", "hybrid"]:
        recall, reciprocal = 0.0, 0.0
        for item in cases:
            hits = [
                hit.card_id
                for hit in index.search(
                    SearchRequest(query=item["query"], limit=5), strategy=strategy
                ).items
            ]
            if item["id"] in hits:
                recall += 1
                reciprocal += 1 / (hits.index(item["id"]) + 1)
        metrics[strategy] = {
            "recall_at_5": recall / len(cases),
            "mrr_at_5": reciprocal / len(cases),
        }
    return {
        "queries": len(cases),
        "cards": len(cards),
        "dataset": "synthetic-regression-v1",
        "label_review": "AI-authored; teammate review pending",
        "metrics": metrics,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
