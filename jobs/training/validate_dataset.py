"""Structural checks; approved export rejects any unlabelled/draft record."""

from typing import Any

import argparse
import json
from pathlib import Path
from shared.contracts import StudentProfileInput
from shared.scoring import ScoreRequest, DimensionScore

D = {"demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"}


def main() -> Any:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=Path("data/local/finetune/candidates.jsonl"))
    p.add_argument("--out", type=Path, default=Path("data/local/finetune"))
    p.add_argument("--export-approved", action="store_true")
    a = p.parse_args()
    rows = [json.loads(x) for x in a.input.read_text(encoding="utf8").splitlines() if x]
    ids = set()
    cards = {
        c["id"]: c
        for c in (
            json.loads(s)
            for s in Path("data/local/cards.jsonl").read_text(encoding="utf8").splitlines()
            if s
        )
    }
    for r in rows:
        assert (
            r["dimension"] in D
            and r["rubric_version"]
            and r["student_profile"]["synthetic"] is True
        )
        StudentProfileInput.model_validate(
            {
                k: r["student_profile"][k]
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
        ScoreRequest.model_validate(
            {
                "idea": r["input"]["idea"],
                "dimension": r["dimension"],
                "rubric_version": r["rubric_version"],
                "evidence": r["input"]["evidence"],
            }
        )
        assert r["label_status"] in {"unlabelled", "draft", "human_verified"}
        assert len(r["evidence"]) == len(r["evidence_ids"])
        if not r["evidence"]:
            assert r.get("expected_abstention") is True
        for ev in r["evidence"]:
            assert (
                ev["evidence_id"] in r["evidence_ids"]
                and ev["evidence_id"] == ev["card_id"] + "#c0"
            )
            assert (
                ev["quote"] == cards[ev["card_id"]]["text"]
                and ev["source_url"] == cards[ev["card_id"]]["url"]
            )
        assert r["example_id"] not in ids
        ids.add(r["example_id"])
    if a.export_approved:
        from jobs.training.section10_verdict import OUTPUT, normalized, verify

        verify()  # Fail closed if the independent Section 10 list is missing or overlaps.
        verdict = json.loads(OUTPUT.read_text(encoding="utf8"))
        verdict_ids = {x["idea_id"] for x in verdict}
        verdict_titles = {normalized(x["idea"]["title"]) for x in verdict}
        if any(
            r["idea_id"] in verdict_ids or normalized(r["idea_title"]) in verdict_titles
            for r in rows
        ):
            raise SystemExit("Refusing export: Section 10 verdict idea overlaps training records")
        approved = [
            r
            for r in rows
            if r["label_status"] == "human_verified"
            and r.get("reviewer_identity")
            and r.get("review_status") == "approved"
            and r.get("label")
        ]
        if len(approved) != len(rows):
            raise SystemExit("Refusing export: non-human-verified records present")
        for r in approved:
            DimensionScore.model_validate(
                {k: r["label"][k] for k in DimensionScore.model_fields if k in r["label"]}
            )
        (a.out / "approved_train.jsonl").write_text(
            "".join(
                json.dumps(
                    {
                        "messages": [
                            {
                                "role": "system",
                                "content": "Score one dimension with cited evidence under the supplied rubric.",
                            },
                            {"role": "user", "content": json.dumps(r["input"], ensure_ascii=False)},
                            {
                                "role": "assistant",
                                "content": json.dumps(r["label"], ensure_ascii=False),
                            },
                        ]
                    },
                    ensure_ascii=False,
                )
                + "\n"
                for r in approved
            ),
            encoding="utf8",
        )
    dims = {d: sum(r["dimension"] == d for r in rows) for d in sorted(D)}
    if (a.out / "split_manifest.json").exists():
        manifest = json.loads((a.out / "split_manifest.json").read_text(encoding="utf8"))
        groups = [set(manifest[k]) for k in ("training_ideas", "validation_ideas", "heldout_ideas")]
        assert not (groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2])
        assert set.union(*groups) == {r["idea_id"] for r in rows}
        assert not set(manifest.get("verdict_ideas_excluded", [])) & set.union(*groups)
        for name, group in zip(("train", "validation", "heldout"), groups):
            actual = [
                json.loads(s)
                for s in (a.out / f"{name}.jsonl").read_text(encoding="utf8").splitlines()
                if s
            ]
            assert {r["idea_id"] for r in actual} == group and len(actual) == 6 * len(group)
    (a.out / "statistics.json").write_text(
        json.dumps(
            {
                "records": len(rows),
                "ideas": len({r["idea_id"] for r in rows}),
                "dimensions": dims,
                "evidence_supplied_by_dimension": {
                    d: sum(r["dimension"] == d and bool(r["evidence"]) for r in rows)
                    for d in sorted(D)
                },
                "expected_insufficient_evidence": sum(
                    r.get("expected_abstention", False) for r in rows
                ),
                "label_status": {
                    s: sum(r["label_status"] == s for r in rows)
                    for s in ("unlabelled", "draft", "human_verified")
                },
            },
            indent=2,
        ),
        encoding="utf8",
    )
    print("Structural validation passed:", len(rows), "records; dimensions", dims)


if __name__ == "__main__":
    main()
