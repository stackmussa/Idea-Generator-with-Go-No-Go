"""Replay saved Competition/Feasibility responses without a hosted request."""

from typing import Any

import json

from jobs.training.label_dataset import BASE, append, read
from jobs.training.rubric_consistency import check_rubric_consistency
from jobs.training.teacher_schema import TeacherJudgment

SOURCES = ("remaining_pilot_responses.jsonl", "rubric_retest_responses.jsonl")


def replay(base: Any = BASE, write: Any = True) -> Any:
    candidates = {r["example_id"]: r for r in read(base / "candidates.jsonl")}
    quarantined = []
    passed = []
    for filename in SOURCES:
        for saved in read(base / filename):
            if saved["dimension"] not in ("competition", "feasibility"):
                continue
            row = candidates[saved["example_id"]]
            try:
                raw = saved["response"]["choices"][0]["message"]["content"]
                judgment = TeacherJudgment.model_validate(json.loads(raw))
                check_rubric_consistency(row, judgment, require_structured=False)
            except (ValueError, KeyError, IndexError) as exc:
                quarantined.append(
                    {
                        "example_id": row["example_id"],
                        "dimension": row["dimension"],
                        "source_response": filename,
                        "label_status": "quarantined",
                        "reason": str(exc),
                        "resolution": "human_correction_or_evidence_backed_abstention",
                    }
                )
            else:
                passed.append({"example_id": row["example_id"], "source_response": filename})
    result = {
        "replayed": len(quarantined) + len(passed),
        "quarantined": len(quarantined),
        "passed": len(passed),
        "quarantined_records": quarantined,
    }
    if write:
        quarantine_path = base / "rubric_quarantine.jsonl"
        known = {(x.get("source_response"), x["example_id"]) for x in read(quarantine_path)}
        for issue in quarantined:
            key = (issue["source_response"], issue["example_id"])
            if key not in known:
                append(quarantine_path, issue)
                known.add(key)
        (base / "rubric_replay_report.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    return result


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
