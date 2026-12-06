"""Create a separate Step 6B candidate set from curated source-card anchors."""

from typing import Any

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from jobs.training.prepare_dataset import DIMS, PROFILES, RUBRIC
from shared.contracts import StudentProfileInput
from shared.scoring import ScoreRequest

ROOT = Path(__file__).resolve().parents[2]
TECH = re.compile(
    r"\b(built|build|implemented|written|code|python|rust|react|javascript|typescript|browser|cli|api|database|local|server|github|open.source|web app|framework)\b",
    re.I,
)
PAIN = re.compile(
    r"\b(problem|pain|struggl\w*|frustrat\w*|difficult|hard to|wanted|need(?:ed)?|wish|solve|prevent|reduce|kept|couldn.t)\b",
    re.I,
)
RISK = re.compile(
    r"\b(privacy|security|malware|encrypt\w*|credential\w*|permission\w*|unsafe|safety|risk|vulnerab\w*|limitation\w*|data loss|attack\w*)\b",
    re.I,
)


def main() -> Any:
    p = argparse.ArgumentParser()
    p.add_argument("--cards", type=Path, default=ROOT / "data/local/cards.jsonl")
    p.add_argument(
        "--catalog", type=Path, default=ROOT / "data/local/finetune/evidence_first_catalog.json"
    )
    p.add_argument("--out", type=Path, default=ROOT / "data/local/finetune/corrected")
    a = p.parse_args()
    if (a.out / "candidates.jsonl").exists():
        raise SystemExit("Corrected candidates already exist; refusing overwrite")
    cards = [json.loads(s) for s in a.cards.read_text(encoding="utf8").splitlines() if s.strip()]
    if len(cards) != 1546 or len({c["id"] for c in cards}) != 1546:
        raise SystemExit("Unexpected corpus count or duplicate card IDs")
    by_id = {c["id"]: c for c in cards}
    catalog = json.loads(a.catalog.read_text(encoding="utf8"))
    if (
        len(catalog) != 50
        or len({x[0] for x in catalog}) != 50
        or len({x[1].casefold() for x in catalog}) != 50
    ):
        raise SystemExit("Catalog needs 50 unique anchors and ideas")
    a.out.mkdir(parents=True, exist_ok=True)
    backup = a.out / "previous"
    backup.mkdir(exist_ok=True)
    old = a.out.parent
    for name in (
        "candidates.jsonl",
        "draft_labels.jsonl",
        "rejected_labels.jsonl",
        "split_manifest.json",
        "human_review.csv",
        "statistics.json",
    ):
        if (old / name).exists() and not (backup / name).exists():
            shutil.copy2(old / name, backup / name)
    rows = []
    counts = {d: 0 for d in DIMS}
    for i, (card_id, title, description) in enumerate(catalog):
        c = by_id.get(card_id)
        if (
            not c
            or c.get("synthetic")
            or c["source"] != "hackernews"
            or not c.get("text")
            or not c.get("url")
            or not 300 <= len(c["text"]) <= 20000
        ):
            raise SystemExit(f"Invalid or sparse source anchor: {card_id}")
        profile = PROFILES[i]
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
        idea_id = "ef_" + hashlib.sha256((card_id + "|" + title).encode()).hexdigest()[:16]
        for dim in DIMS:
            # A product launch demonstrates a direct alternative; other dimensions need text signals.
            use = bool(
                dim in ("competition", "differentiation")
                or (dim in ("feasibility", "learning") and TECH.search(c["text"]))
                or (dim == "demand_pain" and PAIN.search(c["text"]))
                or (dim == "risk" and RISK.search(c["text"]))
            )
            evidence = (
                [
                    {
                        "evidence_id": card_id + "#c0",
                        "card_id": card_id,
                        "quote": c["text"],
                        "source_url": c["url"],
                        "source": c["source"],
                        "retrieved_at": c["fetched_at"],
                    }
                ]
                if use
                else []
            )
            supplied = [
                {
                    "evidence_id": e["evidence_id"],
                    "card_id": e["card_id"],
                    "quote": e["quote"],
                    "source": e["source"],
                    "url": e["source_url"],
                    "retrieved_at": e["retrieved_at"],
                    "synthetic": False,
                }
                for e in evidence
            ]
            idea = {"title": title, "text": description}
            ScoreRequest.model_validate(
                {"dimension": dim, "rubric_version": RUBRIC, "idea": idea, "evidence": supplied}
            )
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
                    "evidence_ids": [e["evidence_id"] for e in evidence],
                    "evidence": evidence,
                    "evidence_selection": "direct_alternative"
                    if dim in ("competition", "differentiation")
                    else ("topic_signal" if use else "insufficient_dimension_evidence"),
                    "expected_abstention": not use,
                    "student_profile": profile,
                    "input": {
                        "idea": idea,
                        "dimension": dim,
                        "rubric_version": RUBRIC,
                        "evidence": supplied,
                        "student_profile": profile,
                    },
                }
            )
            counts[dim] += int(use)
    (a.out / "candidates.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8"
    )
    (a.out / "provenance.json").write_text(
        json.dumps(
            {
                "corpus_sha256": hashlib.sha256(a.cards.read_bytes()).hexdigest(),
                "catalog_sha256": hashlib.sha256(a.catalog.read_bytes()).hexdigest(),
                "backup_files": sorted(x.name for x in backup.iterdir()),
                "source_anchors": len(catalog),
                "evidence_supplied_by_dimension": counts,
                "previous_drafts_not_reused": True,
            },
            indent=2,
        ),
        encoding="utf8",
    )
    print(
        "Ideas:",
        len(catalog),
        "candidates:",
        len(rows),
        "evidence counts:",
        counts,
        "backups:",
        len(list(backup.iterdir())),
    )


if __name__ == "__main__":
    main()
