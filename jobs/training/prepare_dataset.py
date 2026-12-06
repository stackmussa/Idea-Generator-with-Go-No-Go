"""Build synthetic idea/evidence scoring candidates; labels remain explicitly empty."""

from typing import Any

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIMS = ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")
RUBRIC = "rubrics@step5.v1"
PROFILES = [
    {
        "profile_id": f"synthetic_profile_{i + 1:02d}",
        "synthetic": True,
        "skills": skills,
        "hours_per_week": h,
        "weeks_available": 12,
        "team_size": 1,
        "compute": {"low": "laptop", "medium": "free_gpu"}[comp],
        "goal": {"learn": "course_project"}[goal] if goal == "learn" else goal,
        "interests": [interest],
    }
    for i, (skills, h, comp, goal, interest) in enumerate(
        [
            (
                ["Python", "SQL", "Research", "Git", "Writing"],
                8,
                "low",
                "learn",
                "civic technology",
            ),
            (
                ["TypeScript", "React", "Accessibility", "Git", "Design"],
                10,
                "medium",
                "portfolio",
                "accessibility",
            ),
            (["Python", "Data analysis", "APIs", "Git", "Testing"], 6, "low", "learn", "open data"),
            (
                ["JavaScript", "Databases", "UX research", "Git", "Writing"],
                12,
                "medium",
                "startup",
                "education",
            ),
            (["Python", "Security", "Linux", "Git", "Documentation"], 5, "low", "learn", "privacy"),
        ]
        * 10
    )
]


def main() -> Any:
    IDEAS = json.loads((ROOT / "data/local/finetune/legacy_ideas.json").read_text(encoding="utf8"))
    p = argparse.ArgumentParser()
    p.add_argument("--cards", type=Path, default=ROOT / "data/local/cards.jsonl")
    p.add_argument("--out", type=Path, default=ROOT / "data/local/finetune")
    p.add_argument("--limit", type=int, default=600)
    a = p.parse_args()
    cards = [json.loads(s) for s in a.cards.read_text(encoding="utf-8").splitlines() if s.strip()]
    cards = [
        c
        for c in cards
        if not c.get("synthetic") and c.get("id") and c.get("url") and c.get("text")
    ]
    cards.sort(key=lambda c: c["id"])
    # Rank evidence by idea-specific terms; source snippets are always copied exactly.
    rows = []
    for i, (title, desc) in enumerate(IDEAS):
        terms = set((title + " " + desc).lower().split())
        ranked = sorted(
            cards,
            key=lambda c: (
                -sum(
                    w
                    in (
                        c.get("text", "")
                        + " "
                        + c.get("name", "")
                        + " "
                        + " ".join(c.get("niche_tags", []))
                    ).lower()
                    for w in terms
                    if len(w) > 4
                ),
                c["id"],
            ),
        )
        # Distinct cards per idea; deterministic fallback is visible in provenance.
        chosen = ranked[:6]
        idea_id = "idea_" + hashlib.sha256(title.encode()).hexdigest()[:16]
        for j, dim in enumerate(DIMS):
            c = chosen[j]
            quote = c["text"]
            profile = PROFILES[i % len(PROFILES)]
            eid = c["id"] + "#c0"
            inp = {
                "idea": {"title": title, "text": desc},
                "dimension": dim,
                "rubric_version": RUBRIC,
                "evidence": [
                    {
                        "evidence_id": eid,
                        "card_id": c["id"],
                        "quote": quote,
                        "source": c.get("source"),
                        "url": c["url"],
                        "retrieved_at": c["fetched_at"],
                        "synthetic": False,
                    }
                ],
                "student_profile": profile,
            }
            rows.append(
                {
                    "example_id": f"{idea_id}:{dim}",
                    "idea_id": idea_id,
                    "idea_title": title,
                    "dimension": dim,
                    "rubric_version": RUBRIC,
                    "label_status": "unlabelled",
                    "score": None,
                    "confidence": None,
                    "evidence_ids": [eid],
                    "evidence": [
                        {
                            "evidence_id": eid,
                            "card_id": c["id"],
                            "quote": quote,
                            "source_url": c["url"],
                            "source": c.get("source"),
                            "retrieved_at": c["fetched_at"],
                        }
                    ],
                    "student_profile": profile,
                    "input": inp,
                }
            )
    rows = rows[: a.limit]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "candidates.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8"
    )
    fields = [
        "example_id",
        "idea_id",
        "idea_title",
        "dimension",
        "rubric_version",
        "evidence_id",
        "source_url",
        "quotation",
        "draft_score",
        "corrected_score",
        "confidence",
        "citation_validity",
        "quotation_accuracy",
        "reviewer_identity",
        "review_status",
    ]
    with (a.out / "human_review.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for x in rows[: max(60, len(rows) // 5)]:
            w.writerow(
                {
                    "example_id": x["example_id"],
                    "idea_id": x["idea_id"],
                    "idea_title": x["idea_title"],
                    "dimension": x["dimension"],
                    "rubric_version": RUBRIC,
                    "evidence_id": x["evidence_ids"][0],
                    "source_url": x["evidence"][0]["source_url"],
                    "quotation": x["evidence"][0]["quote"],
                    "review_status": "pending",
                }
            )
    print(
        f"{len(IDEAS)} ideas, {len(rows)} unlabelled candidates, {min(len(rows), max(60, len(rows) // 5))} review rows"
    )


if __name__ == "__main__":
    main()
