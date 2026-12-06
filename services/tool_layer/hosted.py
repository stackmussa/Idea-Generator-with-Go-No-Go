"""Bounded Groq completion through M5; the scorer has no external egress."""
import asyncio
import json
import time
import re
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

from shared.hosted_scoring import HostedCompletionRequest, HostedCompletionResponse


def delay_seconds(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        return max(0.0, float(value))
    except ValueError:
        parts = re.findall(r'(\d+(?:\.\d+)?)([hms])', value.lower())
        if parts:
            return sum(float(number) * {'h': 3600, 'm': 60, 's': 1}[unit]
                       for number, unit in parts)
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return 60.0


class GroqFallback:
    def __init__(self, client: httpx.AsyncClient, *, enabled: bool, key: str,
                 model: str = 'qwen/qwen3.8-27b', max_calls: int = 0):
        self.client, self.enabled, self.key, self.model = client, enabled, key, model
        self.max_calls = max_calls
        self.calls = 0
        self.not_before = 0.0
        self.daily_exhausted = False
        self.lock = asyncio.Lock()

    async def complete(self, request: HostedCompletionRequest) -> HostedCompletionResponse:
        if not self.enabled or not self.key or self.max_calls < 1:
            raise HTTPException(503, 'hosted_fallback_disabled')
        if len(json.dumps(request.payload, ensure_ascii=False)) > 24000:
            raise HTTPException(413, 'hosted_payload_too_large')
        async with self.lock:
            if self.daily_exhausted or self.calls >= self.max_calls:
                raise HTTPException(503, 'hosted_budget_exhausted')
            if time.monotonic() < self.not_before:
                raise HTTPException(429, 'hosted_rate_limited')
            self.calls += 1  # count attempts even when the provider rejects them
            started = time.monotonic()
            try:
                response = await self.client.post(
                    'https://api.groq.com/openai/v1/chat/completions',
                    headers={'Authorization': f'Bearer {self.key}'},
                    json={'model': self.model, 'messages': [
                        {'role': 'system', 'content': request.system +
                         ' Return one compact JSON object only. Keep reason at most 240 characters. A supported answer has has_support, reason, sources, quote, score, confidence. An abstention has has_support:false, sources:[], quote:null, score:null, confidence:0. No markdown.'},
                        {'role': 'user', 'content': json.dumps(request.payload, ensure_ascii=False)}],
                          'response_format': {'type': 'json_object'},
                          'reasoning_effort': 'none', 'max_completion_tokens': 800,
                          'temperature': 0}, timeout=90,
                )
            except httpx.HTTPError as error:
                raise HTTPException(503, 'hosted_transport_unavailable') from error
            self.not_before = time.monotonic() + 61
            if response.status_code == 429:
                self.not_before = max(self.not_before, time.monotonic() + delay_seconds(response.headers.get('retry-after')))
                message = response.text.lower()
                self.daily_exhausted = (
                    response.headers.get('x-ratelimit-remaining-requests') == '0'
                    or any(term in message for term in ('per day', 'daily quota', 'rpd', 'tpd', 'tokens per day'))
                )
                if self.daily_exhausted:
                    self.not_before = max(self.not_before, time.monotonic() +
                        delay_seconds(response.headers.get('x-ratelimit-reset-requests')))
                raise HTTPException(503 if self.daily_exhausted else 429,
                                    'hosted_daily_quota_exhausted' if self.daily_exhausted else 'hosted_rate_limited')
            if response.status_code != 200:
                raise HTTPException(503, 'hosted_provider_unavailable')
            remaining = response.headers.get('x-ratelimit-remaining-tokens')
            if remaining is not None and remaining.isdigit() and int(remaining) < 800:
                self.not_before = max(self.not_before, time.monotonic() + delay_seconds(response.headers.get('x-ratelimit-reset-tokens')))
            try:
                data = response.json()
                raw = data['choices'][0]['message']['content']
                usage = data.get('usage') or {}
                if not isinstance(raw, str) or not raw:
                    raise ValueError('empty completion')
                return HostedCompletionResponse(raw=raw, model=self.model,
                    prompt_tokens=int(usage['prompt_tokens']) if usage.get('prompt_tokens') is not None else None,
                    completion_tokens=int(usage['completion_tokens']) if usage.get('completion_tokens') is not None else None,
                    latency_ms=round((time.monotonic()-started)*1000))
            except (KeyError, IndexError, TypeError, ValueError) as error:
                raise HTTPException(503, 'hosted_response_unavailable') from error
