"""One-time in-place Step 6A contract migration without changing ideas or splits."""

import json
from pathlib import Path
from shared.contracts import StudentProfileInput
from shared.scoring import ScoreRequest

BASE = Path("data/local/finetune")
CARDS = {
    c["id"]: c
    for c in (
        json.loads(s)
        for s in Path("data/local/cards.jsonl").read_text(encoding="utf8").splitlines()
    )
}
for name in ("candidates", "train", "validation", "heldout"):
    path = BASE / f"{name}.jsonl"
    rows = [json.loads(s) for s in path.read_text(encoding="utf8").splitlines() if s.strip()]
    for row in rows:
        profile = row["student_profile"]
        profile["compute"] = {"low": "laptop", "medium": "free_gpu"}.get(
            profile["compute"], profile["compute"]
        )
        profile["goal"] = {"learn": "course_project"}.get(profile["goal"], profile["goal"])
        profile["interests"] = (
            [profile["interests"]]
            if isinstance(profile["interests"], str)
            else profile["interests"]
        )
        StudentProfileInput.model_validate(
            {
                k: profile[k]
                for k in (
                    "skills",
                    "hours_per_week",
                    "weeks_available",
                    "team_size",
                    "compute",
                    "goal",
                    "interests",
                )
            }
        )
        for e in row["evidence"]:
            card_id = e.get("card_id") or e["evidence_id"].split("#")[0]
            card = CARDS[card_id]
            if e["quote"] != card["text"] or e["source_url"] != card["url"]:
                raise SystemExit(f"Corpus mismatch {card_id}")
            e.update(
                {
                    "card_id": card_id,
                    "evidence_id": card_id + "#c0",
                    "retrieved_at": card["fetched_at"],
                }
            )
        row["evidence_ids"] = [e["evidence_id"] for e in row["evidence"]]
        row["input"]["student_profile"] = profile
        row["input"]["evidence"] = [
            {
                "evidence_id": e["evidence_id"],
                "card_id": e["card_id"],
                "quote": e["quote"],
                "source": e["source"],
                "url": e["source_url"],
                "retrieved_at": e["retrieved_at"],
                "synthetic": False,
            }
            for e in row["evidence"]
        ]
        ScoreRequest.model_validate(
            {
                "idea": row["input"]["idea"],
                "dimension": row["dimension"],
                "rubric_version": row["rubric_version"],
                "evidence": row["input"]["evidence"],
            }
        )
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8"
    )
    print(name, len(rows))
