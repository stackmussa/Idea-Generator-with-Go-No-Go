"""Evaluate frozen source-backed queries against a supplied attributed snapshot."""

import argparse
import hashlib
import json
from pathlib import Path

from services.knowledge_base.retrieval import HybridIndex
from shared.evidence import IdeaCard, SearchRequest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--output", type=Path, default=Path("eval/results/live-retrieval.json"))
    args = parser.parse_args()
    content = args.snapshot.read_bytes()
    cards = [
        IdeaCard.model_validate_json(line)
        for line in content.decode("utf-8").splitlines()
        if line.strip()
    ]
    gold = json.loads(Path(__file__).with_name("live_cases.json").read_text())
    cases = gold["cases"]
    if not {key for case in cases for key in case["relevant_ids"]} <= {c.id for c in cards}:
        raise ValueError("Snapshot is missing relevance targets; results would be invalid")
    index = HybridIndex(cards)
    results = {}
    for strategy in ["keyword", "vector", "hybrid"]:
        recall, reciprocal = 0.0, 0.0
        for case in cases:
            hits = [
                item.card_id
                for item in index.search(
                    SearchRequest(query=case["query"], limit=5), strategy=strategy
                ).items
            ]
            expected = set(case["relevant_ids"])
            recall += len(expected & set(hits)) / len(expected)
            reciprocal += next((1 / (i + 1) for i, key in enumerate(hits) if key in expected), 0)
        results[strategy] = {
            "recall_at_5": recall / len(cases),
            "mrr_at_5": reciprocal / len(cases),
        }
    report = {
        "snapshot_sha256": hashlib.sha256(content).hexdigest(),
        "cards": len(cards),
        "queries": len(cases),
        "scope": gold["scope"],
        "label_review": gold["label_review"],
        "metrics": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
