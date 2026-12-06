"""One new sequential Groq request for each of three rubric-quality corrections."""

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
from jobs.training.section10_verdict import verify

ORDER = ("competition", "differentiation", "feasibility")


def main() -> Any:
    verify()  # Independent Section 10 proposals must be excluded before any request.
    key = groq_key()
    if (
        not key
        or os.getenv("LABEL_API_URL", URL) != URL
        or os.getenv("LABEL_MODEL", MODEL) != MODEL
    ):
        raise SystemExit("Exact Groq endpoint, model and key required; no request sent")
    sample = json.loads((BASE / "quality_sample.json").read_text(encoding="utf8"))["examples"]
    selected = {x["dimension"]: x["example_id"] for x in sample}
    if len(selected) != 6 or any(d not in selected for d in ORDER):
        raise SystemExit("Corrected six-dimension sample missing")
    candidates = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    previous = {r["example_id"] for r in read(BASE / "draft_labels.jsonl")}
    if any(selected[d] not in previous for d in ORDER):
        raise SystemExit(
            "Historical pilot draft missing; this is a correction, not a new candidate"
        )
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    attempts = BASE / "rubric_retest_attempts.jsonl"
    responses = BASE / "rubric_retest_responses.jsonl"
    validations = BASE / "rubric_retest_validation.jsonl"
    drafts = BASE / "rubric_retest_drafts.jsonl"
    rate = BASE / "rate_state.json"
    attempted = {r["example_id"] for r in read(attempts)}
    if not attempted.issubset({selected[d] for d in ORDER}):
        raise SystemExit("Unexpected rubric-retest attempt record")
    for index, dimension in enumerate(ORDER, 1):
        example_id = selected[dimension]
        if example_id in attempted:
            print(f"[{index}/3] {dimension} already attempted; skipping without retry", flush=True)
            continue
        allowed, wait, reason = check(rate)
        if not allowed:
            if reason == "daily_quota_exhausted":
                print(
                    f"Daily quota exhausted; no request. Reset wait approximately {wait:.0f}s",
                    flush=True,
                )
                break
            print(f"[{index}/3] waiting {wait:.0f}s for {reason}", flush=True)
            time.sleep(wait)
        row = candidates[example_id]
        payload = make_payload(row, rubric)
        append(
            attempts,
            {
                "example_id": example_id,
                "dimension": dimension,
                "model": MODEL,
                "format": "json_object",
                "purpose": "rubric_quality_correction",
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
        print(f"[{index}/3] requesting {dimension}; no retry", flush=True)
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
            print(f"[{index}/3] HTTP {exc.code}; stopping without retry", flush=True)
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
            print(f"[{index}/3] transport error; stopping without retry", flush=True)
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
            print(f"[{index}/3] local validation rejected response; stopping", flush=True)
            break
        append(
            drafts,
            {
                "example_id": example_id,
                "idea_id": row["idea_id"],
                "dimension": dimension,
                "label_status": "draft",
                "teacher_model": MODEL,
                "supersedes_pilot_draft": True,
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
            f"[{index}/3] saved corrected draft; score={label['score']}; abstained={label['abstained']}",
            flush=True,
        )
    used = [r["response"].get("usage", {}) for r in read(responses)]
    print(
        json.dumps(
            {
                "attempts": len(read(attempts)),
                "responses": len(used),
                "accepted": len(read(drafts)),
                "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in used),
                "completion_tokens": sum(u.get("completion_tokens", 0) for u in used),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
