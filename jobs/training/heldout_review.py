"""Excel-friendly held-out review CSV and strict human-reviewed test export."""

from typing import Any

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from shared.scoring import DimensionScore
from jobs.training.label_dataset import read
from jobs.training.section10_verdict import verify

BASE = Path("data/local/finetune/corrected")
FIELDS = [
    "example_id",
    "idea_id",
    "idea_title",
    "idea_description",
    "dimension",
    "rubric_version",
    "rubric_0",
    "rubric_1",
    "rubric_2",
    "rubric_3",
    "rubric_4",
    "rubric_5",
    "confidence_rule",
    "student_profile_json",
    "student_skills",
    "hours_per_week",
    "weeks_available",
    "total_hours",
    "team_size",
    "compute",
    "goal",
    "interests",
    "evidence_ids_json",
    "evidence_excerpts",
    "source_urls",
    "supplied_evidence_json",
    "hosted_draft_status",
    "hosted_draft_source",
    "hosted_rejection_reason",
    "teacher_score",
    "teacher_confidence",
    "teacher_abstained",
    "teacher_reason",
    "teacher_evidence_ids_json",
    "teacher_supporting_quotes_json",
    "teacher_evidence_relevant",
    "teacher_relevance_reason",
    "corrected_score",
    "corrected_confidence",
    "corrected_reason",
    "corrected_evidence_ids_json",
    "corrected_supporting_quotes_json",
    "corrected_evidence_relevant",
    "corrected_relevance_reason",
    "evidence_validity",
    "citation_validity",
    "quotation_accuracy",
    "reviewer_comments",
    "reviewer_name",
    "assigned_reviewer",
    "review_status",
]
REVIEW_FIELDS = FIELDS[FIELDS.index("corrected_score") :]


def available_drafts(base: Any) -> Any:
    drafts = {}
    for name in (
        "draft_labels.jsonl",
        "rubric_retest_drafts.jsonl",
        "representative_18_drafts.jsonl",
        "representative_18_recovered_drafts.jsonl",
        "final5_drafts.jsonl",
    ):
        for record in read(base / name):
            drafts[record["example_id"]] = (name, record["label"])
    return drafts


def raw_judgments(base: Any) -> Any:
    raw = {}
    for name in (
        "remaining_pilot_responses.jsonl",
        "rubric_retest_responses.jsonl",
        "full_responses.jsonl",
    ):
        for record in read(base / name):
            try:
                raw[record["example_id"]] = (
                    name,
                    json.loads(record["response"]["choices"][0]["message"]["content"]),
                )
            except (ValueError, KeyError, IndexError, TypeError):
                pass
    return raw


def prepare(base: Any, path: Any) -> Any:
    verify()
    existing_by_id = {}
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != FIELDS:
                raise ValueError("Existing review CSV columns differ; refusing to overwrite")
            existing = list(reader)
        existing_by_id = {row["example_id"]: row for row in existing}
        if len(existing) != 60 or len(existing_by_id) != 60:
            raise ValueError("Existing review CSV must contain 60 distinct examples")
    heldout = read(base / "heldout.jsonl")
    if len(heldout) != 60:
        raise ValueError("Expected exactly 60 held-out examples")
    if existing_by_id and set(existing_by_id) != {row["example_id"] for row in heldout}:
        raise ValueError("Existing review CSV does not match held-out examples")
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    drafts = available_drafts(base)
    raw = raw_judgments(base)
    quarantine = {r["example_id"]: r["reason"] for r in read(base / "rubric_quarantine.jsonl")}
    for name in ("representative_18_replay_remaining_quarantine.jsonl", "final5_quarantine.jsonl"):
        quarantine.update({r["example_id"]: r["reason"] for r in read(base / name)})
    output = []
    for index, row in enumerate(heldout):
        example_id = row["example_id"]
        dimension = row["dimension"]
        profile = row["student_profile"]
        source, label = drafts.get(example_id, ("", {}))
        has_validated_draft = bool(label)
        if not label and example_id in raw:
            source, label = raw[example_id]
        if example_id in quarantine and source != "final5_drafts.jsonl":
            status = "QUARANTINED_NO_VALID_DRAFT"
        elif not has_validated_draft:
            status = "NO_HOSTED_DRAFT"
        else:
            status = (
                "HOSTED_DRAFT_ABSTENTION" if label.get("abstained") else "HOSTED_DRAFT_NUMERICAL"
            )
        evidence = row["evidence"]
        output.append(
            {
                "example_id": example_id,
                "idea_id": row["idea_id"],
                "idea_title": row["idea_title"],
                "idea_description": row["input"]["idea"]["text"],
                "dimension": dimension,
                "rubric_version": row["rubric_version"],
                **{f"rubric_{level}": rubric[dimension][level] for level in range(6)},
                "confidence_rule": rubric["confidence"],
                "student_profile_json": json.dumps(profile, ensure_ascii=False),
                "student_skills": "; ".join(profile["skills"]),
                "hours_per_week": profile["hours_per_week"],
                "weeks_available": profile["weeks_available"],
                "total_hours": profile["hours_per_week"] * profile["weeks_available"],
                "team_size": profile["team_size"],
                "compute": profile["compute"],
                "goal": profile["goal"],
                "interests": "; ".join(profile["interests"]),
                "evidence_ids_json": json.dumps([e["evidence_id"] for e in evidence]),
                "evidence_excerpts": "\n\n".join(
                    f"{e['evidence_id']}: {e['quote'][:1400]}" for e in evidence
                ),
                "source_urls": "\n".join(dict.fromkeys(e["source_url"] for e in evidence)),
                "supplied_evidence_json": json.dumps(evidence, ensure_ascii=False),
                "hosted_draft_status": status,
                "hosted_draft_source": source,
                "hosted_rejection_reason": quarantine.get(example_id, "")
                if status.startswith("QUARANTINED")
                else "",
                "teacher_score": label.get("score") if label.get("score") is not None else "",
                "teacher_confidence": label.get("confidence", ""),
                "teacher_abstained": str(label.get("abstained", "")).lower(),
                "teacher_reason": label.get("reason", ""),
                "teacher_evidence_ids_json": json.dumps(label.get("evidence_ids", [])),
                "teacher_supporting_quotes_json": json.dumps(
                    label.get("supporting_quotes", []), ensure_ascii=False
                ),
                "teacher_evidence_relevant": str(label.get("evidence_relevant", "")).lower(),
                "teacher_relevance_reason": label.get("relevance_reason", ""),
                "assigned_reviewer": "Mussa" if index < 30 else "Nisar",
                "review_status": "pending",
            }
        )
        if example_id in existing_by_id:
            previous = existing_by_id[example_id]
            if previous.get("review_status", "").strip().lower() not in ("", "pending"):
                output[-1] = {field: previous.get(field, "") for field in FIELDS}
            else:
                output[-1].update({field: previous.get(field, "") for field in REVIEW_FIELDS})
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(output)
    temporary.replace(path)
    return Counter(r["hosted_draft_status"] for r in output)


def reviewed_label(candidate: Any, review: Any) -> Any:
    usable = review["hosted_draft_status"].startswith("HOSTED_DRAFT")

    def value(corrected: Any, teacher: Any) -> Any:
        if review[corrected].strip():
            return review[corrected].strip()
        if usable:
            return review[teacher].strip()
        raise ValueError(f"{candidate['example_id']}: {corrected} required without a valid draft")

    score_text = review["corrected_score"].strip()
    reason_text = review["corrected_reason"].strip()
    intentional_abstention = (
        not score_text
        and review["evidence_validity"].strip().casefold() == "insufficient"
        and reason_text.lstrip().casefold().startswith("abstain:")
    )
    if intentional_abstention:
        score_text = "abstain"
    elif not score_text and usable:
        score_text = review["teacher_score"].strip() or "abstain"
    if (
        usable
        and review["corrected_score"].strip()
        and review["corrected_score"].strip() != review["teacher_score"].strip()
        and not review["corrected_reason"].strip()
    ):
        raise ValueError(f"{candidate['example_id']}: changed score requires corrected_reason")
    if score_text.lower() in ("abstain", "null"):
        score = None
    elif score_text in ("0", "1", "2", "3", "4", "5"):
        score = int(score_text)
    else:
        raise ValueError(f"{candidate['example_id']}: enter corrected_score 0..5 or abstain")
    if score is None:
        confidence = 0.0
        # Parse the reviewed JSON cells to reject malformed data, then emit the
        # M10 abstention contract. Insufficient evidence may be relevant; it
        # cannot be attached as a scoring citation or quotation.
        reviewed_ids = json.loads(review["corrected_evidence_ids_json"].strip() or "[]")
        reviewed_quotes = json.loads(review["corrected_supporting_quotes_json"].strip() or "[]")
        if not isinstance(reviewed_ids, list) or not isinstance(reviewed_quotes, list):
            raise ValueError(
                f"{candidate['example_id']}: reviewed evidence fields must be JSON arrays"
            )
        evidence_ids = []
        quotes = []
        relevance = review["corrected_evidence_relevant"].strip().lower() or "false"
        reason = (
            review["corrected_reason"].strip()
            or "Human reviewer marked evidence insufficient for this dimension."
        )
        relevance_reason = (
            review["corrected_relevance_reason"].strip()
            or "No sufficient relevant evidence supports a numerical judgment."
        )
    else:
        confidence = float(value("corrected_confidence", "teacher_confidence"))
        evidence_ids = json.loads(value("corrected_evidence_ids_json", "teacher_evidence_ids_json"))
        quotes = json.loads(
            value("corrected_supporting_quotes_json", "teacher_supporting_quotes_json")
        )
        relevance = value("corrected_evidence_relevant", "teacher_evidence_relevant").lower()
        reason = value("corrected_reason", "teacher_reason")
        relevance_reason = value("corrected_relevance_reason", "teacher_relevance_reason")
    if relevance not in ("true", "false"):
        raise ValueError("Evidence relevance must be true or false")
    label = {
        "dimension": candidate["dimension"],
        "score": score,
        "confidence": confidence,
        "evidence_ids": evidence_ids,
        "features": {},
        "reason": reason,
        "rubric_version": candidate["rubric_version"],
        "model": "human_review",
        "mock": False,
        "abstained": score is None,
        "gate_facts": [],
        "supporting_quotes": quotes,
        "evidence_relevant": relevance == "true",
        "relevance_reason": relevance_reason,
    }
    DimensionScore.model_validate(
        {key: label[key] for key in DimensionScore.model_fields if key in label}
    )
    supplied = {e["evidence_id"]: e["quote"] for e in candidate["evidence"]}
    if not set(evidence_ids) <= set(supplied):
        raise ValueError("Unknown evidence ID")
    if label["abstained"]:
        if quotes:
            raise ValueError("Abstention has quotations")
    elif (
        not label["evidence_relevant"]
        or not quotes
        or {q["evidence_id"] for q in quotes} != set(evidence_ids)
    ):
        raise ValueError("Numerical score lacks relevant cited quotations")
    for quote in quotes:
        if (
            quote["evidence_id"] not in supplied
            or quote["quote"] not in supplied[quote["evidence_id"]]
        ):
            raise ValueError("Inexact quotation")
    return label


def export_reviewed(base: Any, path: Any, output: Any) -> Any:
    verify()
    heldout = read(base / "heldout.jsonl")
    manifest = json.loads((base / "split_manifest.json").read_text(encoding="utf8"))
    if {r["idea_id"] for r in heldout} != set(manifest["heldout_ideas"]):
        raise ValueError("Held-out partition mismatch")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reviews = list(csv.DictReader(stream))
    by_id = {r["example_id"]: r for r in reviews}
    if len(reviews) != 60 or len(by_id) != 60 or set(by_id) != {r["example_id"] for r in heldout}:
        raise ValueError("Review CSV must contain exactly the 60 held-out examples")
    records = []
    numerical = []
    abstentions = 0
    for candidate in heldout:
        review = by_id[candidate["example_id"]]
        if (
            review["review_status"].strip().lower() not in {"approved", "done"}
            or not review["reviewer_name"].strip()
        ):
            raise ValueError(f"{candidate['example_id']}: reviewer name and approval required")
        if review["evidence_validity"].strip().lower() not in ("valid", "insufficient"):
            raise ValueError(f"{candidate['example_id']}: evidence validity must be checked")
        label = reviewed_label(candidate, review)
        if not label["abstained"] and review["evidence_validity"].strip().lower() != "valid":
            raise ValueError(f"{candidate['example_id']}: numerical score requires valid evidence")
        check = "not_applicable" if label["abstained"] else "valid"
        citation = review["citation_validity"].strip().lower()
        quotation = review["quotation_accuracy"].strip().lower()
        citation_ok = citation == check or (
            not label["abstained"] and citation in {"corroborated_via_mirror", "pass"}
        )
        quotation_ok = quotation == check or (
            not label["abstained"] and quotation in {"exact", "pass"}
        )
        if not citation_ok or not quotation_ok:
            raise ValueError(f"{candidate['example_id']}: citation/quotation checks required")
        if label["abstained"]:
            if (
                label["score"] is not None
                or label["confidence"] != 0.0
                or label["evidence_ids"]
                or label["supporting_quotes"]
                or label["gate_facts"]
            ):
                raise ValueError(f"{candidate['example_id']}: invalid abstention encoding")
            abstentions += 1
        else:
            numerical.append(label)
        records.append(
            {
                "example_id": candidate["example_id"],
                "idea_id": candidate["idea_id"],
                "reviewer_name": review["reviewer_name"].strip(),
                "messages": [
                    {
                        "role": "system",
                        "content": "Score one dimension with cited evidence under the supplied rubric.",
                    },
                    {"role": "user", "content": json.dumps(candidate["input"], ensure_ascii=False)},
                    {"role": "assistant", "content": json.dumps(label, ensure_ascii=False)},
                ],
            }
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise ValueError("Evaluation file exists; refusing to overwrite")
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf8"
    )
    # Validate the serialized assistant payloads against the production M10 contract.
    for record in read(temporary):
        payload = json.loads(record["messages"][2]["content"])
        DimensionScore.model_validate(
            {key: payload[key] for key in DimensionScore.model_fields if key in payload}
        )
    temporary.replace(output)
    from collections import Counter

    distribution = Counter(str(label["score"]) for label in numerical)
    metrics = {
        "records": len(records),
        "unique_example_ids": len({r["example_id"] for r in records}),
        "numerical_examples": len(numerical),
        "abstentions": abstentions,
        "numerical_score_distribution": dict(sorted(distribution.items())),
        "numerical_mean_score": sum(label["score"] for label in numerical) / len(numerical)
        if numerical
        else None,
        "abstention_rate_all_examples": abstentions / len(records) if records else 0.0,
        "abstention_confidence_all_zero": True,
        "evaluation_file": str(output),
    }
    output.with_name("test_metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    return len(records)


def main() -> Any:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--import-completed", action="store_true")
    parser.add_argument("--eval-out", type=Path)
    args = parser.parse_args()
    path = args.csv or args.base / "heldout_review_step6b.csv"
    if args.import_completed:
        output = args.eval_out or args.base / "final" / "test.jsonl"
        print(
            "Exported",
            export_reviewed(args.base, path, output),
            "reviewed evaluation records to",
            output,
        )
    else:
        counts = prepare(args.base, path)
        print("Prepared 60 rows; Mussa=30, Nisar=30; statuses", dict(counts), "at", path)


if __name__ == "__main__":
    main()
