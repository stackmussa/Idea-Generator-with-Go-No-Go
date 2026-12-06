"""Export locally valid, unverified Groq drafts for a preliminary SFT run."""

from typing import Any

import json
from collections import Counter
from pathlib import Path

from jobs.training.label_dataset import MODEL, read, validate
from jobs.training.section10_verdict import verify

BASE = Path("data/local/finetune/corrected")
SOURCES = (
    "draft_labels.jsonl",
    "rubric_retest_drafts.jsonl",
    "representative_18_drafts.jsonl",
    "representative_18_recovered_drafts.jsonl",
    "final5_drafts.jsonl",
)


def export(base: Any = BASE) -> Any:
    section10 = verify()
    candidates = read(base / "candidates.jsonl")
    by_id = {r["example_id"]: r for r in candidates}
    if len(by_id) != 300:
        raise ValueError("Expected 300 distinct corrected candidates")
    manifest = json.loads((base / "split_manifest.json").read_text(encoding="utf8"))
    groups = {
        name: set(manifest[name])
        for name in ("training_ideas", "validation_ideas", "heldout_ideas")
    }
    if any(
        groups[a] & groups[b]
        for a, b in (
            ("training_ideas", "validation_ideas"),
            ("training_ideas", "heldout_ideas"),
            ("validation_ideas", "heldout_ideas"),
        )
    ):
        raise ValueError("Idea partitions overlap")
    if set.union(*groups.values()) != {r["idea_id"] for r in candidates}:
        raise ValueError("Partition does not cover candidates")
    quarantined = {r["example_id"] for r in read(base / "rubric_quarantine.jsonl")}
    questionable = {
        r["example_id"] for r in read(base / "representative_18_replay_abstention_review.jsonl")
    }
    remaining_quarantine = {
        r["example_id"] for r in read(base / "representative_18_replay_remaining_quarantine.jsonl")
    }
    drafts = {}
    for source in SOURCES:
        for item in read(base / source):
            drafts[item["example_id"]] = (source, item)
    output: dict[str, list[dict[str, Any]]] = {"train": [], "validation": []}
    exclusions: Counter[str] = Counter()
    for example_id, (source, item) in drafts.items():
        row = by_id.get(example_id)
        if not row:
            exclusions["unknown_candidate"] += 1
            continue
        if row["idea_id"] in groups["heldout_ideas"]:
            exclusions["heldout"] += 1
            continue
        if (
            example_id in quarantined
            or example_id in questionable
            or (example_id in remaining_quarantine and source != "final5_drafts.jsonl")
        ):
            exclusions["quarantined_or_questionable"] += 1
            continue
        label = item["label"]
        try:
            validate(row, label)
        except (ValueError, KeyError, TypeError):
            exclusions["failed_local_validation"] += 1
            continue
        if label["model"] != MODEL:
            raise ValueError("Unexpected teacher model")
        target = dict(label)
        target["model"] = "qwen2.5-3b-instruct-lora@step6c"
        rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
        dimension = row["dimension"]
        anchors = "; ".join(f"{i}: {text}" for i, text in enumerate(rubric[dimension]))
        system = f"Score only {dimension} using {row['rubric_version']}. Rubric levels: {anchors}. {rubric['abstention']} Reply with one M10 JSON object only."
        record = {
            "example_id": example_id,
            "idea_id": row["idea_id"],
            "label_status": "unverified_teacher_draft",
            "teacher_model": MODEL,
            "source_checkpoint": source,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(row["input"], ensure_ascii=False)},
                {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)},
            ],
        }
        partition = "train" if row["idea_id"] in groups["training_ideas"] else "validation"
        output[partition].append(record)
    destination = base / "preliminary"
    destination.mkdir(exist_ok=True)
    for partition, records in output.items():
        records.sort(key=lambda r: r["example_id"])
        (destination / f"{partition}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf8"
        )
    records = output["train"] + output["validation"]
    stats = {
        "status": "preliminary_unverified_teacher_drafts",
        "counts": {name: len(rows) for name, rows in output.items()},
        "numeric": sum(
            json.loads(r["messages"][2]["content"])["score"] is not None for r in records
        ),
        "abstentions": sum(
            json.loads(r["messages"][2]["content"])["score"] is None for r in records
        ),
        "dimensions": dict(
            Counter(json.loads(r["messages"][2]["content"])["dimension"] for r in records)
        ),
        "scores": dict(
            Counter(
                "abstain"
                if (score := json.loads(r["messages"][2]["content"])["score"]) is None
                else str(score)
                for r in records
            )
        ),
        "excluded_drafts": dict(exclusions),
        "labelled_shortfall_to_300": 300 - len(records),
        "training_ideas": len({r["idea_id"] for r in output["train"]}),
        "validation_ideas": len({r["idea_id"] for r in output["validation"]}),
        "heldout_examples_in_training": 0,
        "section10_exclusion": section10,
    }
    (destination / "manifest.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf8")
    return stats


if __name__ == "__main__":
    print(json.dumps(export(), indent=2))
