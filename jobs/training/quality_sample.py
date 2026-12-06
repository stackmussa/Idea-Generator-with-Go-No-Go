"""Check six source-backed candidate examples without assigning scores or reviews."""

import json
from pathlib import Path

BASE = Path("data/local/finetune/corrected")
rows = [
    json.loads(s)
    for s in (BASE / "candidates.jsonl").read_text(encoding="utf8").splitlines()
    if s.strip()
]
sample = []
picks = json.loads((BASE / "quality_picks.json").read_text(encoding="utf8"))
for dim, title, excerpt, note in picks:
    row = next(r for r in rows if r["dimension"] == dim and r["idea_title"] == title)
    assert len(row["evidence"]) == 1 and excerpt in row["evidence"][0]["quote"]
    sample.append(
        {
            "example_id": row["example_id"],
            "idea_title": title,
            "dimension": dim,
            "evidence_id": row["evidence_ids"][0],
            "source_url": row["evidence"][0]["source_url"],
            "exact_excerpt": excerpt,
            "local_relevance_note": note,
            "assessment": "plausible_topic_support; score and citation validity unreviewed",
        }
    )
(BASE / "quality_sample.json").write_text(
    json.dumps(
        {
            "method": "six AI-assisted local spot checks; no human review or score assigned",
            "examples": sample,
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf8",
)
print("Six distinct idea/dimension samples matched exact corpus quotations")
