"""Groq quota observations; never retries a request automatically."""

from typing import Any

import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

OBSERVED_OUTPUT_TPM = 1000  # Account's actual 429 response, 2026-12-05.
OUTPUT_CAP = 1024  # Requested allowance; the observed account OTPM is a stricter ceiling.
EFFECTIVE_OUTPUT_CAP = min(OUTPUT_CAP, OBSERVED_OUTPUT_TPM)
MIN_INTERVAL_SECONDS = 61  # One capped response per rolling minute stays within observed OTPM.


def seconds(value: Any, now: Any = None) -> Any:
    if not value:
        return None
    value = str(value).strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    parts = re.findall(r"(\d+(?:\.\d+)?)([hms])", value.lower())
    if parts:
        return sum(float(n) * {"h": 3600, "m": 60, "s": 1}[unit] for n, unit in parts)
    try:
        return max(
            0.0,
            (parsedate_to_datetime(value) - (now or datetime.now(timezone.utc))).total_seconds(),
        )
    except (TypeError, ValueError, OverflowError):
        return None


def summarize(headers: Any) -> Any:
    h = {str(k).lower(): str(v) for k, v in headers.items()}
    return {
        k: h[k]
        for k in (
            "retry-after",
            "x-ratelimit-limit-requests",
            "x-ratelimit-remaining-requests",
            "x-ratelimit-reset-requests",
            "x-ratelimit-limit-tokens",
            "x-ratelimit-remaining-tokens",
            "x-ratelimit-reset-tokens",
        )
        if k in h
    }


def classify_429(headers: Any, message: Any) -> Any:
    h = summarize(headers)
    text = message.lower()
    daily = h.get("x-ratelimit-remaining-requests") == "0" or any(
        phrase in text for phrase in ("per day", "daily quota", "rpd", "tpd", "tokens per day")
    )
    return {
        "kind": "daily_quota_exhausted" if daily else "temporary_rate_limit",
        "retry_after_seconds": seconds(h.get("retry-after")),
        "request_reset_seconds": seconds(h.get("x-ratelimit-reset-requests")),
        "token_reset_seconds": seconds(h.get("x-ratelimit-reset-tokens")),
        "headers": h,
    }


def record(path: Path, headers: Any, usage: Any = None, error: Any = None, now: Any = None) -> Any:
    now = now or datetime.now(timezone.utc)
    h = summarize(headers)
    reset = seconds(h.get("x-ratelimit-reset-tokens"), now)
    remaining = h.get("x-ratelimit-remaining-tokens")
    not_before = now + timedelta(seconds=MIN_INTERVAL_SECONDS)
    if remaining is not None and int(remaining) < EFFECTIVE_OUTPUT_CAP and reset is not None:
        not_before = max(not_before, now + timedelta(seconds=reset))
    classification = classify_429(headers, error) if error is not None else None
    if classification:
        wait = (
            classification["request_reset_seconds"]
            if classification["kind"] == "daily_quota_exhausted"
            else classification["retry_after_seconds"]
        )
        if wait is not None:
            not_before = max(not_before, now + timedelta(seconds=wait))
    state = {
        "observed_at": now.isoformat(),
        "not_before": not_before.isoformat(),
        "headers": h,
        "usage": usage or {},
        "limit": classification,
    }
    path.write_text(json.dumps(state, indent=2), encoding="utf8")
    return state


def check(path: Path, now: Any = None) -> Any:
    if not path.exists():
        return True, 0.0, "no saved quota observation"
    now = now or datetime.now(timezone.utc)
    state = json.loads(path.read_text(encoding="utf8"))
    wait = max(0.0, (datetime.fromisoformat(state["not_before"]) - now).total_seconds())
    if wait > 0:
        return False, wait, (state.get("limit") or {}).get("kind", "minute pacing")
    return True, 0.0, "quota pacing elapsed"
