"""Independent AI proposals for the 60 held-out rows; never a human review."""

from typing import Any

import csv
import json
from collections import Counter
from pathlib import Path

from shared.scoring import DimensionScore
from jobs.training.label_dataset import read
from jobs.training.section10_verdict import verify
from jobs.training.heldout_review import available_drafts

BASE = Path("data/local/finetune/corrected")
MODEL = "codex_ai_review@2026-12-05"

# Each non-null proposal is a separate evidence-grounded judgment. The quote
# must occur verbatim in the evidence supplied for that candidate dimension.
# Omitted dimensions have no supplied evidence and therefore abstain.


def generate(base: Any = BASE) -> Any:
    proposals = json.loads((base / "ai_proposal_inputs.json").read_text(encoding="utf8"))
    verify()
    rows = read(base / "heldout.jsonl")
    if len(rows) != 60:
        raise ValueError("Expected 60 held-out candidates")
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    drafts = available_drafts(base)
    output = []
    for row in rows:
        title = row["idea_title"]
        dimension = row["dimension"]
        example_id = row["example_id"]
        if title not in proposals:
            raise ValueError(f"No review plan for {title}")
        evidence = row["evidence"]
        score, confidence, quote, reason = proposals[title].get(
            dimension,
            (
                None,
                0,
                None,
                f"No evidence was supplied for {dimension} on this idea. The idea and synthetic profile alone do not establish this rubric level.",
            ),
        )
        if score is not None and not evidence:
            raise ValueError(f"{example_id}: numerical score without evidence")
        if score is None:
            evidence_ids = []
            quotes = []
            relevant = False
        else:
            matches = [item for item in evidence if quote in item["quote"]]
            if len(matches) != 1 or not quote or len(quote) < 12:
                raise ValueError(f"{example_id}: inexact or ambiguous quote")
            evidence_ids = [matches[0]["evidence_id"]]
            quotes = [{"evidence_id": matches[0]["evidence_id"], "quote": quote}]
            relevant = True
        label = {
            "dimension": dimension,
            "score": score,
            "confidence": confidence,
            "evidence_ids": evidence_ids,
            "features": {},
            "reason": reason,
            "rubric_version": row["rubric_version"],
            "model": MODEL,
            "mock": False,
            "abstained": score is None,
            "gate_facts": [],
            "supporting_quotes": quotes,
            "evidence_relevant": relevant,
            "relevance_reason": reason
            if relevant
            else "Supplied evidence is absent or insufficient for this dimension.",
        }
        DimensionScore.model_validate(
            {key: label[key] for key in DimensionScore.model_fields if key in label}
        )
        teacher = drafts.get(example_id)
        teacher_label = teacher[1] if teacher else None
        comparison = (
            "no_valid_hosted_draft"
            if not teacher_label
            else "same_score_pending_human_check"
            if teacher_label.get("score") == score
            else "different_score_pending_human_check"
        )
        output.append(
            {
                "example_id": example_id,
                "idea_id": row["idea_id"],
                "idea_title": title,
                "dimension": dimension,
                "rubric_version": row["rubric_version"],
                "rubric_anchor": rubric[dimension][score]
                if score is not None
                else rubric["abstention"],
                "input": row["input"],
                "student_profile": row["student_profile"],
                "evidence": evidence,
                "ai_review_status": "proposed_pending_human_confirmation",
                "human_review_status": "pending",
                "human_reviewer": "",
                "teacher_draft_source": teacher[0] if teacher else None,
                "teacher_draft_label": teacher_label,
                "comparison": comparison,
                "ai_proposed_label": label,
                "review_findings": {
                    "evidence_relevant": relevant,
                    "canonical_ids_valid": all(
                        q["evidence_id"] in {e["evidence_id"] for e in evidence} for q in quotes
                    ),
                    "exact_quotations_valid": all(
                        q["quote"]
                        in next(
                            e["quote"] for e in evidence if e["evidence_id"] == q["evidence_id"]
                        )
                        for q in quotes
                    ),
                    "unsupported_assumptions": "See score rationale; single-source claims remain tentative."
                    if score is not None
                    else "No numeric inference made.",
                },
            }
        )
    if len({r["example_id"] for r in output}) != 60:
        raise ValueError("Duplicate held-out proposal")
    out = base / "ai_reviewed_heldout_proposals.jsonl"
    out.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in output), encoding="utf8"
    )
    csv_path = base / "ai_reviewed_heldout_confirmation.csv"
    fields = [
        "example_id",
        "idea_title",
        "dimension",
        "rubric_anchor",
        "evidence_ids",
        "source_urls",
        "teacher_score",
        "ai_proposed_score",
        "ai_proposed_confidence",
        "ai_proposed_reason",
        "ai_supporting_quotes_json",
        "comparison",
        "assigned_reviewer",
        "human_corrected_score",
        "human_corrected_confidence",
        "human_comments",
        "human_reviewer",
        "human_review_status",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\r\n")
        writer.writeheader()
        for index, record in enumerate(output):
            label = record["ai_proposed_label"]
            teacher = record["teacher_draft_label"] or {}
            writer.writerow(
                {
                    "example_id": record["example_id"],
                    "idea_title": record["idea_title"],
                    "dimension": record["dimension"],
                    "rubric_anchor": record["rubric_anchor"],
                    "evidence_ids": json.dumps([e["evidence_id"] for e in record["evidence"]]),
                    "source_urls": "\n".join(e["source_url"] for e in record["evidence"]),
                    "teacher_score": teacher.get("score", ""),
                    "ai_proposed_score": label["score"]
                    if label["score"] is not None
                    else "abstain",
                    "ai_proposed_confidence": label["confidence"],
                    "ai_proposed_reason": label["reason"],
                    "ai_supporting_quotes_json": json.dumps(
                        label["supporting_quotes"], ensure_ascii=False
                    ),
                    "comparison": record["comparison"],
                    "assigned_reviewer": "Mussa" if index < 30 else "Nisar",
                    "human_review_status": "pending",
                }
            )
    return Counter(
        "abstain" if r["ai_proposed_label"]["score"] is None else r["ai_proposed_label"]["score"]
        for r in output
    )


if __name__ == "__main__":
    print(json.dumps({"ai_proposals": 60, "score_distribution": generate()}, default=dict))
