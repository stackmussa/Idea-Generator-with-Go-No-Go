"""Read-only validation of 18 saved Groq responses; write separate replay artifacts."""

from typing import Any

import hashlib
import json

from jobs.training.label_dataset import BASE, MODEL, read
from jobs.training.teacher_schema import parse_teacher_response_with_audit

RAW_FILE = "representative_18_responses.jsonl"


def replay(base: Any = BASE, write: Any = False) -> Any:
    rows = {r["example_id"]: r for r in read(base / "candidates.jsonl")}
    responses = read(base / RAW_FILE)
    if len(responses) != 18 or len({r["example_id"] for r in responses}) != 18:
        raise ValueError("Expected 18 unique saved representative responses")
    original_quarantine = {
        r["example_id"] for r in read(base / "representative_18_quarantine.jsonl")
    }
    recovered = []
    abstentions: list[dict[str, Any]] = []
    human_review: list[dict[str, Any]] = []
    remaining = []
    for saved in responses:
        example_id = saved["example_id"]
        row = rows[example_id]
        raw = saved["response"]["choices"][0]["message"]["content"]
        provenance = {
            "example_id": example_id,
            "dimension": row["dimension"],
            "source_response": RAW_FILE,
            "raw_sha256": hashlib.sha256(raw.encode("utf8")).hexdigest(),
        }
        try:
            label, audit, normalization = parse_teacher_response_with_audit(row, raw)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            remaining.append(
                {
                    **provenance,
                    "status": "quarantined",
                    "reason": f"{type(exc).__name__}: {exc}"[:1600],
                    "resolution": "human_correction_or_evidence_backed_abstention",
                }
            )
            continue
        if label["abstained"]:
            item = {
                **provenance,
                "status": "valid_abstention" if not row["evidence"] else "human_review_required",
                "evidence_supplied": bool(row["evidence"]),
                "copied_old_format_example": (
                    label["reason"] == "The supplied evidence does not support this dimension."
                    and label["relevance_reason"]
                    == "The supplied source has no relevant support for this idea."
                ),
            }
            (human_review if row["evidence"] else abstentions).append(item)
            continue
        if example_id not in original_quarantine:
            raise ValueError(
                f"Unexpected numerical response outside historical quarantine: {example_id}"
            )
        recovered.append(
            {
                **provenance,
                "idea_id": row["idea_id"],
                "label_status": "draft",
                "teacher_model": MODEL,
                "label": label,
                "rubric_audit": audit,
                "normalization": normalization,
                "review_status": "pending_human_review",
                "usage": saved["response"].get("usage", {}),
            }
        )
    report = {
        "saved_responses": len(responses),
        "recoverable_numerical_drafts": len(recovered),
        "valid_abstentions_without_evidence": len(abstentions),
        "evidence_bearing_abstentions_for_human_review": len(human_review),
        "remaining_quarantined": len(remaining),
        "normalization": "Only nonapplicable audit fields are ignored for Demand/Pain, Differentiation, Risk and Learning; no M10 judgment field, score, citation, quote or rubric condition is supplied or changed.",
        "recovered_examples": [
            {
                "example_id": r["example_id"],
                "ignored_fields": r["normalization"]["ignored_nonapplicable_audit_fields"],
            }
            for r in recovered
        ],
        "abstentions_for_review": human_review,
        "remaining": remaining,
    }
    if write:
        outputs = {
            "representative_18_recovered_drafts.jsonl": "".join(
                json.dumps(r, ensure_ascii=False) + "\n" for r in recovered
            ),
            "representative_18_replay_abstention_review.jsonl": "".join(
                json.dumps(r, ensure_ascii=False) + "\n" for r in human_review
            ),
            "representative_18_replay_remaining_quarantine.jsonl": "".join(
                json.dumps(r, ensure_ascii=False) + "\n" for r in remaining
            ),
            "representative_18_replay_report.json": json.dumps(report, ensure_ascii=False, indent=2)
            + "\n",
        }
        for name, content in outputs.items():
            path = base / name
            if (
                name == "representative_18_replay_abstention_review.jsonl"
                and path.exists()
                and path.read_text(encoding="utf8") != content
            ):
                raise ValueError("Abstention review file changed; refusing to overwrite human work")
            path.write_text(content, encoding="utf8")
    return report


if __name__ == "__main__":
    result = replay(write=True)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "saved_responses",
                    "recoverable_numerical_drafts",
                    "valid_abstentions_without_evidence",
                    "evidence_bearing_abstentions_for_human_review",
                    "remaining_quarantined",
                )
            },
            indent=2,
        )
    )
