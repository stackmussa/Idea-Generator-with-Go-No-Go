"""One-shot sequential pilot for the five remaining dimensions."""

from typing import Any

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from jobs.training.groq_rate import check, classify_429, record, summarize
from jobs.training.label_dataset import BASE, MODEL, URL, append, error_detail, read
from jobs.training.pilot_dataset import groq_key
from jobs.training.single_demand_pilot import make_payload
from jobs.training.teacher_schema import parse_teacher_response

ORDER = ("competition", "differentiation", "feasibility", "risk", "learning")


def main() -> Any:
    key = groq_key()
    if (
        not key
        or os.getenv("LABEL_API_URL", URL) != URL
        or os.getenv("LABEL_MODEL", MODEL) != MODEL
    ):
        raise SystemExit("Exact Groq endpoint, model and key required; no request sent")
    sample = json.loads((BASE / "quality_sample.json").read_text(encoding="utf8"))["examples"]
    selected = {x["dimension"]: x["example_id"] for x in sample}
    if set(ORDER) - set(selected) or len(selected) != 6:
        raise SystemExit("Corrected six-dimension sample missing")
    candidates = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    attempts = BASE / "remaining_pilot_attempts.jsonl"
    responses = BASE / "remaining_pilot_responses.jsonl"
    validations = BASE / "remaining_pilot_validation.jsonl"
    drafts = BASE / "draft_labels.jsonl"
    rate = BASE / "rate_state.json"
    attempted = {x["example_id"] for x in read(attempts)}
    completed = {x["example_id"] for x in read(drafts)}
    if len(attempted) > 5 or not attempted.issubset({selected[d] for d in ORDER}):
        raise SystemExit("Unexpected prior remaining-pilot attempt records")
    if selected["demand_pain"] not in completed:
        raise SystemExit("Accepted Demand/Pain draft is missing; no request sent")
    for index, dimension in enumerate(ORDER, 1):
        example_id = selected[dimension]
        if example_id in attempted or example_id in completed:
            print(f"[{index}/5] already attempted or completed; skipping", flush=True)
            continue
        allowed, wait, reason = check(rate)
        if not allowed:
            if reason == "daily_quota_exhausted":
                print(
                    f"Daily quota exhausted; stop. Reset wait approximately {wait:.0f}s", flush=True
                )
                break
            print(f"[{index}/5] waiting {wait:.0f}s for {reason}", flush=True)
            time.sleep(wait)
        row = candidates[example_id]
        payload = make_payload(
            row, rubric
        )  # Validates the exact corrected input before logging an attempt.
        append(
            attempts,
            {
                "example_id": example_id,
                "dimension": dimension,
                "model": MODEL,
                "format": "json_object",
            },
        )
        request = urllib.request.Request(
            URL,
            data=json.dumps(payload).encode("utf8"),
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "SCD-Project-Step6B/1.0",
            },
            method="POST",
        )
        print(f"[{index}/5] requesting {dimension}; no retry", flush=True)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                headers = dict(response.headers.items())
                data = json.load(response)
        except urllib.error.HTTPError as exc:
            detail = error_detail(exc, key)
            category = classify_429(exc.headers, detail) if exc.code == 429 else None
            record(rate, exc.headers, error=detail if exc.code == 429 else None)
            append(
                validations,
                {
                    "example_id": example_id,
                    "dimension": dimension,
                    "status": "http_error",
                    "http_status": exc.code,
                    "detail": detail,
                    "rate_limit": category,
                    "headers": summarize(exc.headers),
                },
            )
            print(f"[{index}/5] HTTP {exc.code}; stopping without retry", flush=True)
            break
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            append(
                validations,
                {
                    "example_id": example_id,
                    "dimension": dimension,
                    "status": "transport_error",
                    "detail": str(exc)[:200],
                },
            )
            print(f"[{index}/5] transport error; stopping without retry", flush=True)
            break
        append(
            responses,
            {
                "example_id": example_id,
                "dimension": dimension,
                "response": data,
                "headers": summarize(headers),
            },
        )
        record(rate, headers, usage=data.get("usage", {}))
        try:
            label = parse_teacher_response(row, data["choices"][0]["message"]["content"])
        except Exception as exc:
            append(
                validations,
                {
                    "example_id": example_id,
                    "dimension": dimension,
                    "status": "rejected",
                    "detail": str(exc)[:1000],
                    "usage": data.get("usage", {}),
                },
            )
            print(f"[{index}/5] local validation rejected response; stopping", flush=True)
            break
        append(
            drafts,
            {
                "example_id": example_id,
                "idea_id": row["idea_id"],
                "dimension": dimension,
                "label_status": "draft",
                "teacher_model": MODEL,
                "label": label,
                "usage": data.get("usage", {}),
            },
        )
        append(
            validations,
            {
                "example_id": example_id,
                "dimension": dimension,
                "status": "structurally_accepted",
                "semantic_review": "pending",
                "score": label["score"],
                "abstained": label["abstained"],
                "usage": data.get("usage", {}),
            },
        )
        print(
            f"[{index}/5] saved valid draft; score={label['score']}; abstained={label['abstained']}",
            flush=True,
        )
    print(
        json.dumps(
            {
                "attempts": len(read(attempts)),
                "responses": len(read(responses)),
                "accepted": sum(x["status"] == "structurally_accepted" for x in read(validations)),
            }
        )
    )


if __name__ == "__main__":
    main()
