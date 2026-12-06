"""Bounded, resumable 18-candidate Groq batch; invalid judgments are quarantined."""

from typing import Any

import argparse
import hashlib
import json
import os
import time
import urllib.error
from pathlib import Path

from jobs.training.groq_rate import check, classify_429, record, summarize
from jobs.training.label_dataset import BASE, MODEL, URL, append, call, error_detail, read
from jobs.training.pilot_dataset import groq_key
from jobs.training.section10_verdict import verify
from jobs.training.single_demand_pilot import make_payload
from jobs.training.teacher_schema import parse_teacher_response_with_audit

DIMENSIONS = ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")
PLAN = BASE / "representative_18_plan.json"


def select_plan() -> Any:
    verify()
    manifest = json.loads((BASE / "split_manifest.json").read_text(encoding="utf8"))
    eligible = set(manifest["training_ideas"] + manifest["validation_ideas"])
    prior = {
        r["example_id"]
        for name in (
            "draft_labels.jsonl",
            "rubric_retest_drafts.jsonl",
            "pilot_attempts.jsonl",
            "remaining_pilot_attempts.jsonl",
            "rubric_retest_attempts.jsonl",
        )
        for r in read(BASE / name)
    }
    rows = [
        r
        for r in read(BASE / "candidates.jsonl")
        if r["idea_id"] in eligible and r["example_id"] not in prior
    ]
    rows.sort(
        key=lambda r: hashlib.sha256(
            ("step6b-representative-18:" + r["example_id"]).encode()
        ).hexdigest()
    )
    selected = []
    ideas = set()
    for dimension in DIMENSIONS:
        pool = [r for r in rows if r["dimension"] == dimension and r["idea_id"] not in ideas]
        supported = [r for r in pool if r["evidence"]]
        insufficient = [r for r in pool if not r["evidence"]]
        target = 2 if insufficient else 3
        chosen: list[dict[str, Any]] = []
        for r in supported:
            if r["idea_id"] not in ideas and len(chosen) < target:
                chosen.append(r)
                ideas.add(r["idea_id"])
        if insufficient:
            candidate = next((r for r in insufficient if r["idea_id"] not in ideas), None)
            if candidate:
                chosen.append(candidate)
                ideas.add(candidate["idea_id"])
        if len(chosen) != 3:
            raise ValueError(f"Cannot select three distinct eligible ideas for {dimension}")
        selected.extend(chosen)
    validation = set(manifest["validation_ideas"])
    for dimension in DIMENSIONS:
        if sum(r["idea_id"] in validation for r in selected) >= 4:
            break
        if any(r["dimension"] == dimension and r["idea_id"] in validation for r in selected):
            continue
        for index, current in enumerate(selected):
            if current["dimension"] != dimension or current["idea_id"] in validation:
                continue
            replacement = next(
                (
                    r
                    for r in rows
                    if r["dimension"] == dimension
                    and r["idea_id"] in validation
                    and r["idea_id"] not in ideas
                    and bool(r["evidence"]) == bool(current["evidence"])
                ),
                None,
            )
            if replacement:
                ideas.remove(current["idea_id"])
                ideas.add(replacement["idea_id"])
                selected[index] = replacement
                break
    if len(selected) != 18 or len(ideas) != 18:
        raise ValueError("Representative plan must have 18 distinct ideas")
    if sum(r["idea_id"] in validation for r in selected) < 3:
        raise ValueError("Representative plan needs validation ideas")
    return {
        "dataset": "corrected",
        "rubric_version": selected[0]["rubric_version"],
        "selection_seed": "step6b-representative-18",
        "human_approval": "pending",
        "examples": [
            {
                "example_id": r["example_id"],
                "idea_id": r["idea_id"],
                "dimension": r["dimension"],
                "evidence_supplied": bool(r["evidence"]),
            }
            for r in selected
        ],
    }


def load_plan() -> Any:
    proposed = select_plan()
    if PLAN.exists():
        saved = json.loads(PLAN.read_text(encoding="utf8"))
        if saved != proposed:
            if (BASE / "representative_18_attempts.jsonl").exists():
                raise ValueError("Saved representative plan differs after requests began")
            PLAN.write_text(json.dumps(proposed, indent=2) + "\n", encoding="utf8")
            return proposed
        return saved
    PLAN.write_text(json.dumps(proposed, indent=2) + "\n", encoding="utf8")
    return proposed


def save_judgment(
    row: Any, response: Any, usage: Any, validation_file: Any, draft_file: Any, quarantine_file: Any
) -> Any:
    example_id = row["example_id"]
    try:
        raw = response["choices"][0]["message"]["content"]
        label, audit, normalization = parse_teacher_response_with_audit(row, raw)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        issue = {
            "example_id": example_id,
            "dimension": row["dimension"],
            "label_status": "quarantined",
            "reason": f"{type(exc).__name__}: {exc}"[:1000],
            "resolution": "human_correction_or_evidence_backed_abstention",
            "usage": usage,
        }
        append(quarantine_file, issue)
        append(
            validation_file,
            {
                "example_id": example_id,
                "status": "quarantined",
                "reason": issue["reason"],
                "usage": usage,
            },
        )
        return "quarantined"
    append(
        draft_file,
        {
            "example_id": example_id,
            "idea_id": row["idea_id"],
            "dimension": row["dimension"],
            "label_status": "draft",
            "teacher_model": MODEL,
            "label": label,
            "rubric_audit": audit,
            "normalization": normalization,
            "semantic_review_required": bool(label["abstained"] and row["evidence"]),
            "usage": usage,
        },
    )
    append(
        validation_file,
        {
            "example_id": example_id,
            "status": "draft",
            "score": label["score"],
            "abstained": label["abstained"],
            "usage": usage,
        },
    )
    return "draft"


def run(plan: Any, prefix: Any = "representative_18") -> Any:
    key = groq_key()
    if (
        not key
        or os.getenv("LABEL_API_URL", URL) != URL
        or os.getenv("LABEL_MODEL", MODEL) != MODEL
    ):
        raise SystemExit("Exact Groq endpoint, model and key required; no request sent")
    rows = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    attempts = BASE / f"{prefix}_attempts.jsonl"
    responses = BASE / f"{prefix}_responses.jsonl"
    validations = BASE / f"{prefix}_validation.jsonl"
    drafts = BASE / f"{prefix}_drafts.jsonl"
    quarantine = BASE / f"{prefix}_quarantine.jsonl"
    rate = BASE / "rate_state.json"
    total = len(plan["examples"])
    response_by_id = {x["example_id"]: x for x in read(responses)}
    validated = {x["example_id"] for x in read(validations)}
    drafted = {x["example_id"] for x in read(drafts)}
    quarantined = {x["example_id"] for x in read(quarantine)}
    for item in plan["examples"]:
        example_id = item["example_id"]
        if example_id in response_by_id and example_id not in validated:
            saved = response_by_id[example_id]
            record(rate, saved.get("headers", {}), usage=saved["response"].get("usage", {}))
            if example_id in drafted:
                append(validations, {"example_id": example_id, "status": "draft_recovered"})
            elif example_id in quarantined:
                append(validations, {"example_id": example_id, "status": "quarantine_recovered"})
            else:
                save_judgment(
                    rows[example_id],
                    saved["response"],
                    saved["response"].get("usage", {}),
                    validations,
                    drafts,
                    quarantine,
                )
            validated.add(example_id)
            print(f"Recovered saved response: {example_id}", flush=True)
    attempted = {x["example_id"] for x in read(attempts)}
    for example_id in attempted - validated - set(response_by_id):
        append(
            quarantine,
            {
                "example_id": example_id,
                "label_status": "quarantined",
                "reason": "Prior request outcome uncertain; no automatic retry",
                "resolution": "manual_investigation",
            },
        )
        append(validations, {"example_id": example_id, "status": "uncertain_outcome"})
    for index, item in enumerate(plan["examples"], 1):
        example_id = item["example_id"]
        if example_id in attempted:
            print(f"[{index}/{total}] checkpointed {example_id}; skip", flush=True)
            continue
        allowed, wait, reason = check(rate)
        if not allowed:
            if reason == "daily_quota_exhausted":
                print(f"Daily quota exhausted; stop before request {index}", flush=True)
                break
            print(f"[{index}/{total}] pacing {wait:.0f}s ({reason})", flush=True)
            time.sleep(wait)
        row = rows[example_id]
        payload = make_payload(row, rubric)
        append(
            attempts,
            {
                "example_id": example_id,
                "dimension": row["dimension"],
                "model": MODEL,
                "format": "json_object",
                "batch": prefix,
            },
        )
        print(f"[{index}/{total}] requesting {row['dimension']} {example_id}", flush=True)
        try:
            response, headers = call(URL, key, payload, timeout=60, with_headers=True)
        except urllib.error.HTTPError as exc:
            detail = error_detail(exc, key)
            limit = classify_429(exc.headers, detail) if exc.code == 429 else None
            record(rate, exc.headers, error=detail if exc.code == 429 else None)
            append(
                validations,
                {
                    "example_id": example_id,
                    "status": "http_error",
                    "code": exc.code,
                    "detail": detail,
                    "rate_limit": limit,
                    "headers": summarize(exc.headers),
                },
            )
            print(f"[{index}/{total}] HTTP {exc.code}; stop without retry", flush=True)
            break
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            append(
                validations,
                {"example_id": example_id, "status": "transport_error", "detail": str(exc)[:200]},
            )
            print(f"[{index}/{total}] transport error; stop without retry", flush=True)
            break
        append(
            responses,
            {
                "example_id": example_id,
                "dimension": row["dimension"],
                "response": response,
                "headers": summarize(headers),
            },
        )
        usage = response.get("usage", {})
        record(rate, headers, usage=usage)
        status = save_judgment(row, response, usage, validations, drafts, quarantine)
        print(f"[{index}/{total}] {status}; used {usage.get('total_tokens', 0)} tokens", flush=True)
    print(
        json.dumps(
            {
                "planned": total,
                "attempted": len(read(attempts)),
                "drafts": len(read(drafts)),
                "quarantined": len(read(quarantine)),
            }
        ),
        flush=True,
    )


def final_five_plan() -> Any:
    verify()
    path = BASE / "representative_18_replay_remaining_quarantine.jsonl"
    unresolved = read(path)
    ids = [r["example_id"] for r in unresolved]
    if len(ids) != 5 or len(set(ids)) != 5:
        raise ValueError("Expected exactly five distinct unresolved representative candidates")
    candidates = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    plan = {
        "dataset": "corrected",
        "source": str(path),
        "examples": [
            {
                "example_id": example_id,
                "idea_id": candidates[example_id]["idea_id"],
                "dimension": candidates[example_id]["dimension"],
            }
            for example_id in ids
        ],
    }
    plan_path = BASE / "final5_plan.json"
    if plan_path.exists():
        if json.loads(plan_path.read_text(encoding="utf8")) != plan:
            raise ValueError("Saved final-five plan differs; no request sent")
    else:
        plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf8")
    return plan


def main() -> Any:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--plan", action="store_true", help="Create/verify the local plan only; no API call"
    )
    mode.add_argument(
        "--run", action="store_true", help="Send at most one request per planned example"
    )
    mode.add_argument(
        "--final-five-plan",
        action="store_true",
        help="Verify five unresolved IDs without an API call",
    )
    mode.add_argument(
        "--verify-five",
        action="store_true",
        help="One-shot final verification of five unresolved IDs",
    )
    args = parser.parse_args()
    if args.final_five_plan or args.verify_five:
        plan = final_five_plan()
        if args.final_five_plan:
            print(
                json.dumps(
                    {
                        "planned": len(plan["examples"]),
                        "examples": [x["example_id"] for x in plan["examples"]],
                    },
                    indent=2,
                )
            )
        else:
            run(plan, prefix="final5")
        return
    plan = load_plan()
    if args.plan:
        print(
            json.dumps(
                {
                    "planned": len(plan["examples"]),
                    "dimensions": {
                        d: sum(x["dimension"] == d for x in plan["examples"]) for d in DIMENSIONS
                    },
                    "file": str(PLAN),
                },
                indent=2,
            )
        )
    else:
        run(plan)


if __name__ == "__main__":
    main()
