"""Groq draft labelling: explicit mode, resume, strict schema and evidence checks."""

from typing import Any

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from shared.scoring import DimensionScore, ScoreRequest
from shared.contracts import StudentProfileInput
from jobs.training.groq_rate import check, classify_429, record

BASE = Path("data/local/finetune/corrected")
URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "qwen/qwen3.8-27b"


def read(path: Any) -> Any:
    return (
        [json.loads(s) for s in path.read_text(encoding="utf8").splitlines() if s.strip()]
        if path.exists()
        else []
    )


def append(path: Any, row: Any) -> Any:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()


def call(
    url: Any, key: Any, payload: Any = None, timeout: Any = 60, with_headers: Any = False
) -> Any:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload else None,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "SCD-Project-Step6B/1.0",
        },
        method="POST" if payload else "GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = json.load(response)
        return (data, dict(response.headers.items())) if with_headers else data


def error_detail(exc: Any, key: Any) -> Any:
    content_type = exc.headers.get("Content-Type", "unknown").split(";")[0]
    server = exc.headers.get("Server", "unknown")[:60]
    request_id = (
        exc.headers.get("x-request-id")
        or exc.headers.get("x-groq-request-id")
        or exc.headers.get("cf-ray")
        or "none"
    )
    try:
        detail = json.loads(exc.read(4096)).get("error", {})
        message = str(detail.get("message", "")).replace(key, "[redacted]")[:300]
        return f"HTTP {exc.code} {detail.get('code') or detail.get('type') or ''}: {message} [content-type={content_type}; server={server}; request-id={request_id}]"
    except (ValueError, AttributeError):
        return f"HTTP {exc.code} [non-JSON response; content-type={content_type}; server={server}; request-id={request_id}]"


def source_input(row: Any) -> Any:
    evidence = [
        {
            "evidence_id": e["evidence_id"],
            "card_id": e["card_id"],
            "quote": e["quote"],
            "source": e["source"],
            "url": e["source_url"],
            "retrieved_at": e["retrieved_at"],
            "synthetic": False,
        }
        for e in row["evidence"]
    ]
    ScoreRequest.model_validate(
        {
            "dimension": row["dimension"],
            "rubric_version": row["rubric_version"],
            "idea": row["input"]["idea"],
            "evidence": evidence,
        }
    )
    StudentProfileInput.model_validate(
        {
            k: row["student_profile"][k]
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
    return {
        "idea": row["input"]["idea"],
        "dimension": row["dimension"],
        "rubric_version": row["rubric_version"],
        "evidence": evidence,
        "student_profile": row["student_profile"],
    }


def validate(row: Any, label: Any) -> Any:
    score = DimensionScore.model_validate(
        {k: label[k] for k in DimensionScore.model_fields if k in label}
    )
    if (
        score.dimension != row["dimension"]
        or score.rubric_version != row["rubric_version"]
        or score.model != MODEL
        or score.mock
    ):
        raise ValueError("schema provenance mismatch")
    supplied = {e["evidence_id"]: e["quote"] for e in row["evidence"]}
    quotes = label["supporting_quotes"]
    if score.features or score.gate_facts:
        raise ValueError("unverified features or gate facts")
    if not set(score.evidence_ids).issubset(supplied):
        raise ValueError("invalid citation")
    if score.abstained:
        if quotes:
            raise ValueError("abstention quoted evidence")
    elif (
        not label["evidence_relevant"]
        or not quotes
        or {q["evidence_id"] for q in quotes} != set(score.evidence_ids)
    ):
        raise ValueError("evidence irrelevant or unsupported")
    for q in quotes:
        if (
            q["evidence_id"] not in supplied
            or not q["quote"]
            or q["quote"] not in supplied[q["evidence_id"]]
        ):
            raise ValueError("inexact quote")
    if not score.reason.strip() or not label["relevance_reason"].strip():
        raise ValueError("missing reason")


def recover_full_checkpoints(out: Any, rows: Any) -> Any:
    from jobs.training.teacher_schema import parse_teacher_response_with_audit

    drafts = out / "draft_labels.jsonl"
    rejects = out / "rejected_labels.jsonl"
    quarantine = out / "rubric_quarantine.jsonl"
    responses = read(out / "full_responses.jsonl")
    attempts = read(out / "full_attempts.jsonl")
    finished = {x["example_id"] for path in (drafts, rejects, quarantine) for x in read(path)}
    response_ids = {x["example_id"] for x in responses}
    if len(response_ids) != len(responses):
        raise ValueError("Duplicate full-run response checkpoint")
    recovered = 0
    for saved in responses:
        example_id = saved["example_id"]
        if example_id in finished:
            continue
        row = rows[example_id]
        response = saved["response"]
        usage = response.get("usage", {})
        try:
            label, audit, normalization = parse_teacher_response_with_audit(
                row, response["choices"][0]["message"]["content"]
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            append(
                quarantine,
                {
                    "example_id": example_id,
                    "dimension": row["dimension"],
                    "label_status": "quarantined",
                    "reason": f"{type(exc).__name__}: {exc}"[:1000],
                    "resolution": "human_correction_or_evidence_backed_abstention",
                },
            )
        else:
            append(
                drafts,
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
        recovered += 1
    for attempt in attempts:
        example_id = attempt["example_id"]
        if example_id not in response_ids and example_id not in finished:
            append(
                quarantine,
                {
                    "example_id": example_id,
                    "label_status": "quarantined",
                    "reason": "Prior request outcome uncertain; no automatic retry",
                    "resolution": "manual_investigation",
                },
            )
            finished.add(example_id)
    return recovered


def prioritize_full_rows(rows: Any, manifest: Any) -> Any:
    priority = {
        idea_id: rank
        for rank, key in enumerate(("heldout_ideas", "training_ideas", "validation_ideas"))
        for idea_id in manifest[key]
    }
    return sorted(rows, key=lambda row: priority[row["idea_id"]])


def main() -> Any:
    from jobs.training.single_demand_pilot import make_payload
    from jobs.training.teacher_schema import parse_teacher_response_with_audit
    from jobs.training.pilot_dataset import groq_key

    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=BASE / "candidates.jsonl")
    p.add_argument("--out", type=Path, default=BASE)
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument("--check-model", action="store_true")
    m.add_argument("--pilot", action="store_true")
    m.add_argument("--full", action="store_true")
    p.add_argument("--interval-seconds", type=float, default=12)
    p.add_argument("--timeout-seconds", type=float, default=60)
    p.add_argument("--max-retries", type=int, default=0)
    a = p.parse_args()
    url = os.getenv("LABEL_API_URL", URL)
    model = os.getenv("LABEL_MODEL", MODEL)
    key = groq_key()
    if url != URL or model != MODEL or not key:
        raise SystemExit("Exact Groq endpoint, model and key required; no request sent")
    if a.max_retries != 0 or a.interval_seconds < 1 or a.timeout_seconds < 10:
        raise SystemExit("Use no automatic retries, interval >= 1 second, timeout >= 10 seconds")
    if a.pilot:
        raise SystemExit(
            "Use jobs.training.pilot_dataset for the corrected six-example one-shot pilot"
        )
    if a.full:
        from jobs.training.section10_verdict import verify
        from jobs.training.replay_rubric_quality import replay

        verify()
        replay(a.out)  # Preserve historical drafts; mark invalid judgments separately.
    try:
        models = call(URL.replace("/chat/completions", "/models"), key, timeout=20)
    except urllib.error.HTTPError as exc:
        detail = error_detail(exc, key)
        if a.check_model or exc.code != 403:
            raise SystemExit(f"Model-list check failed: {detail}") from None
        print(
            f"Model-list check denied ({detail}); pilot will verify the exact model through chat completion"
        )
    else:
        if MODEL not in {x["id"] for x in models.get("data", [])}:
            raise SystemExit("Exact model unavailable to this account; no substitution")
        print("Exact account model available:", MODEL)
    if a.check_model:
        return
    rows = read(a.input)
    if a.full:
        recovered = recover_full_checkpoints(a.out, {r["example_id"]: r for r in rows})
        if recovered:
            print(f"Recovered {recovered} saved full-run responses locally", flush=True)
        manifest = json.loads((a.out / "split_manifest.json").read_text(encoding="utf8"))
        rows = prioritize_full_rows(rows, manifest)
    if a.pilot:
        chosen: dict[str, Any] = {}
        for row in rows:
            chosen.setdefault(row["dimension"], row)
        if len(chosen) != 6:
            raise SystemExit("Pilot needs six dimensions")
        rows = list(chosen.values())
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    drafts = a.out / "draft_labels.jsonl"
    rejects = a.out / "rejected_labels.jsonl"
    attempts = a.out / "full_attempts.jsonl"
    done = {
        x["example_id"]
        for name in (
            drafts,
            rejects,
            attempts,
            a.out / "rubric_retest_drafts.jsonl",
            a.out / "rubric_quarantine.jsonl",
            a.out / "representative_18_attempts.jsonl",
            a.out / "representative_18_drafts.jsonl",
            a.out / "representative_18_recovered_drafts.jsonl",
            a.out / "final5_attempts.jsonl",
            a.out / "final5_drafts.jsonl",
        )
        for x in read(name)
    }
    requests = pt = ct = success = 0
    for index, row in enumerate(rows, 1):
        if row["example_id"] in done:
            continue
        print(f"[{index}/{len(rows)}] {row['example_id']} preparing", flush=True)
        try:
            source_input(row)
            d = row["dimension"]
            payload = make_payload(row, rubric)
        except Exception as exc:
            append(
                rejects,
                {"example_id": row["example_id"], "kind": "invalid_input", "reason": str(exc)},
            )
            print(f"[{index}/{len(rows)}] rejected invalid input", flush=True)
            continue
        for attempt in range(a.max_retries + 1):
            print(
                f"[{index}/{len(rows)}] request {attempt + 1}/{a.max_retries + 1}; timeout {a.timeout_seconds:g}s",
                flush=True,
            )
            allowed, wait, quota_reason = check(a.out / "rate_state.json")
            if not allowed:
                if quota_reason == "daily_quota_exhausted":
                    raise SystemExit(
                        f"Daily Groq quota exhausted; retry after {wait:.0f}s in a later run"
                    )
                print(
                    f"[{index}/{len(rows)}] quota pacing {wait:.0f}s ({quota_reason})", flush=True
                )
                time.sleep(wait)
            else:
                time.sleep(a.interval_seconds)
            try:
                append(
                    attempts,
                    {
                        "example_id": row["example_id"],
                        "dimension": d,
                        "model": MODEL,
                        "format": "json_object",
                    },
                )
                requests += 1
                response, headers = call(
                    url, key, payload, timeout=a.timeout_seconds, with_headers=True
                )
                record(a.out / "rate_state.json", headers, usage=response.get("usage", {}))
                usage = response.get("usage", {})
                pt += usage.get("prompt_tokens", 0)
                ct += usage.get("completion_tokens", 0)
                append(
                    a.out / "full_responses.jsonl",
                    {"example_id": row["example_id"], "response": response},
                )
                label, audit, normalization = parse_teacher_response_with_audit(
                    row, response["choices"][0]["message"]["content"]
                )
                append(
                    drafts,
                    {
                        "example_id": row["example_id"],
                        "idea_id": row["idea_id"],
                        "dimension": d,
                        "label_status": "draft",
                        "teacher_model": MODEL,
                        "label": label,
                        "rubric_audit": audit,
                        "normalization": normalization,
                        "semantic_review_required": bool(label["abstained"] and row["evidence"]),
                        "usage": usage,
                    },
                )
                success += 1
                print(
                    f"[{index}/{len(rows)}] saved draft; abstained={label['abstained']}; requests={requests}; tokens={pt + ct}",
                    flush=True,
                )
                break
            except urllib.error.HTTPError as exc:
                reason = error_detail(exc, key)
                if exc.code == 429:
                    limit = classify_429(exc.headers, reason)
                    record(a.out / "rate_state.json", exc.headers, error=reason)
                    append(
                        rejects,
                        {
                            "example_id": row["example_id"],
                            "kind": "rate_limited",
                            "reason": reason,
                            "rate_limit": limit,
                        },
                    )
                    raise SystemExit(
                        f"Groq rate limit ({limit['kind']}); {reason}; stopped without retry"
                    ) from None
                if exc.code in (400, 401, 403, 404):
                    raise SystemExit(f"Groq request failed: {reason}; no retry") from None
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                reason = f"{type(exc).__name__}: {exc}"
                append(
                    a.out / "rubric_quarantine.jsonl",
                    {
                        "example_id": row["example_id"],
                        "dimension": d,
                        "label_status": "quarantined",
                        "reason": reason[:1000],
                        "resolution": "human_correction_or_evidence_backed_abstention",
                    },
                )
                print(f"[{index}/{len(rows)}] quarantined invalid judgment; continuing", flush=True)
                break
            except urllib.error.URLError as exc:
                reason = f"{type(exc).__name__}: {exc}"
            if attempt == a.max_retries:
                append(
                    rejects,
                    {
                        "example_id": row["example_id"],
                        "kind": "failed_or_rejected",
                        "reason": reason,
                    },
                )
                print(f"[{index}/{len(rows)}] rejected: {reason}", flush=True)
    print(
        json.dumps(
            {
                "requests": requests,
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "new_drafts": success,
            }
        )
    )


if __name__ == "__main__":
    main()
