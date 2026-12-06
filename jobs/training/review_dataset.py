"""Regenerate held-out review package from saved drafts; never marks review complete."""

import argparse
import csv
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--base", type=Path, default=Path("data/local/finetune"))
BASE = parser.parse_args().base
rows = [
    json.loads(s) for s in (BASE / "heldout.jsonl").read_text(encoding="utf8").splitlines() if s
]
drafts = (
    {
        r["example_id"]: r
        for r in (
            json.loads(s)
            for s in (BASE / "draft_labels.jsonl").read_text(encoding="utf8").splitlines()
            if s
        )
    }
    if (BASE / "draft_labels.jsonl").exists()
    else {}
)
if (BASE / "rubric_retest_drafts.jsonl").exists():
    drafts.update(
        {
            r["example_id"]: r
            for r in (
                json.loads(s)
                for s in (BASE / "rubric_retest_drafts.jsonl")
                .read_text(encoding="utf8")
                .splitlines()
                if s
            )
        }
    )
if (BASE / "rubric_quarantine.jsonl").exists():
    quarantined = {
        r["example_id"]
        for r in (
            json.loads(s)
            for s in (BASE / "rubric_quarantine.jsonl").read_text(encoding="utf8").splitlines()
            if s
        )
    }
    drafts = {
        example_id: draft for example_id, draft in drafts.items() if example_id not in quarantined
    }
fields = [
    "example_id",
    "idea_id",
    "idea_title",
    "dimension",
    "rubric_version",
    "student_profile_json",
    "supplied_evidence_json",
    "teacher_model",
    "draft_score",
    "draft_confidence",
    "draft_reason",
    "draft_evidence_ids",
    "draft_supporting_quotes_json",
    "teacher_evidence_relevant",
    "teacher_relevance_reason",
    "corrected_score",
    "corrected_confidence",
    "evidence_relevance",
    "citation_validity",
    "quotation_accuracy",
    "reviewer_comments",
    "reviewer_identity",
    "assigned_reviewer",
    "review_status",
]
if (BASE / "human_review.csv").exists():
    with (BASE / "human_review.csv").open(encoding="utf-8-sig", newline="") as existing:
        if any(
            any(
                r.get(k)
                for k in (
                    "reviewer_identity",
                    "corrected_score",
                    "corrected_confidence",
                    "evidence_relevance",
                    "citation_validity",
                    "quotation_accuracy",
                    "reviewer_comments",
                )
            )
            or r.get("review_status") not in ("", "pending")
            for r in csv.DictReader(existing)
        ):
            raise SystemExit("Existing review entries found; preserve them and merge manually")
with (BASE / "human_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fields)
    w.writeheader()
    for i, row in enumerate(rows):
        draft = drafts.get(row["example_id"], {})
        label = draft.get("label", {})
        w.writerow(
            {
                "example_id": row["example_id"],
                "idea_id": row["idea_id"],
                "idea_title": row["idea_title"],
                "dimension": row["dimension"],
                "rubric_version": row["rubric_version"],
                "student_profile_json": json.dumps(row["student_profile"], ensure_ascii=False),
                "supplied_evidence_json": json.dumps(row["evidence"], ensure_ascii=False),
                "teacher_model": draft.get("teacher_model", ""),
                "draft_score": label.get("score", ""),
                "draft_confidence": label.get("confidence", ""),
                "draft_reason": label.get("reason", ""),
                "draft_evidence_ids": json.dumps(label.get("evidence_ids", [])),
                "draft_supporting_quotes_json": json.dumps(
                    label.get("supporting_quotes", []), ensure_ascii=False
                ),
                "teacher_evidence_relevant": label.get("evidence_relevant", ""),
                "teacher_relevance_reason": label.get("relevance_reason", ""),
                "assigned_reviewer": "Mussa" if i < 30 else "Nisar",
                "review_status": "pending",
            }
        )
print("Review rows:", len(rows), "drafts included:", sum(r["example_id"] in drafts for r in rows))
