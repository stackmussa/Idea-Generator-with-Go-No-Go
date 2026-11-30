"""Bounded HTTPS access. No redirects, proxy inheritance or private IP access."""

import asyncio
import ipaddress
import json
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from fastapi import HTTPException

from shared.tool_contracts import FetchRequest, FetchResponse
from services.tool_layer.sanitize import clean, clean_json
from services.tool_layer.robots import allowed


@dataclass(frozen=True)
class Settings:
    mode: str = "mock"
    domains: tuple[str, ...] = ("example.com",)
    timeout: float = 3.0
    per_minute: int = 10
    max_bytes: int = 65536
    cache_seconds: int = 300
    retries: int = 2
    robots: bool = True
    domain_limits: tuple[tuple[str, int], ...] = ()

    def __post_init__(self) -> None:
        if self.mode not in {"mock", "live"} or not 0 < self.timeout <= 10:
            raise ValueError("Invalid tool mode or timeout")
        if not 1 <= self.per_minute <= 1000 or not 1 <= self.max_bytes <= 65536:
            raise ValueError("Invalid tool request limits")
        if not self.domains or len(self.domains) > 100:
            raise ValueError("An explicit bounded domain allow-list is required")
        if any(not 1 <= value <= 1000 for _, value in self.domain_limits):
            raise ValueError("Invalid domain rate limit")
        for domain in self.domains:
            if domain != domain.lower() or urlsplit("https://" + domain).hostname != domain:
                raise ValueError("Use exact lowercase hostnames, without ports or wildcards")
            if any(c in domain for c in "/:@*?#"):
                raise ValueError("Invalid allow-list hostname")


def resolve(host: str) -> list[str]:
    return list(
        {str(entry[4][0]) for entry in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    )


class Fetcher:
    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient,
        resolver: Callable[[str], list[str]] = resolve,
    ) -> None:
        self.settings, self.client, self.resolver = settings, client, resolver
        self.rates: dict[str, tuple[float, int]] = {}
        self.cache: dict[str, tuple[float, FetchResponse]] = {}
        self.policies: dict[str, tuple[float, str]] = {}
        self.blocked_until: dict[str, float] = {}
        self.locks: dict[str, asyncio.Lock] = {}

    async def fetch(self, request: FetchRequest) -> FetchResponse:
        parts = urlsplit(str(request.url))
        host = parts.hostname or ""
        if (
            parts.scheme != "https"
            or parts.port not in {None, 443}
            or parts.username
            or parts.password
            or parts.fragment
        ):
            raise HTTPException(403)
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise HTTPException(403)
        if host not in self.settings.domains:
            raise HTTPException(403)
        cached = self.cache.get(str(request.url))
        if self.settings.mode == "live" and cached and cached[0] > time.monotonic():
            return cached[1]
        if self.settings.mode == "mock":
            self.take_rate(host)
            return FetchResponse(
                url=request.url,
                text="Synthetic Step 2 tool response; not public evidence.",
                fetched_at=datetime.now(UTC),
                mock=True,
            )
        try:
            async with (
                asyncio.timeout(self.settings.timeout),
                self.locks.setdefault(host, asyncio.Lock()),
            ):
                if self.blocked_until.get(host, 0) > time.monotonic():
                    raise HTTPException(429)
                result = await asyncio.wait_for(
                    self._live(request, host), timeout=self.settings.timeout
                )
                if len(self.cache) >= 128:
                    self.cache.pop(next(iter(self.cache)))
                self.cache[str(request.url)] = (
                    time.monotonic() + self.settings.cache_seconds,
                    result,
                )
                return result
        except (TimeoutError, httpx.TimeoutException):
            raise HTTPException(504) from None
        except (OSError, httpx.HTTPError, UnicodeError):
            raise HTTPException(503) from None

    async def _live(self, request: FetchRequest, host: str) -> FetchResponse:
        if self.settings.robots:
            policy = self.policies.get(host)
            if policy is None or policy[0] < time.monotonic():
                status, _, data = await self._download(
                    FetchRequest.model_validate({"url": f"https://{host}/robots.txt"}), host
                )
                robot = RobotFileParser()
                if status in {404, 410}:
                    policy_text = "User-agent: *\nDisallow:"
                elif (
                    host == "api.stackexchange.com"
                    and status == 400
                    and json.loads(data).get("error_name") == "no_method"
                ):
                    # Official API has no robots method. Its published API terms
                    # and throttles govern these requests; never ignore a denial.
                    policy_text = "User-agent: *\nDisallow:"
                elif status == 200:
                    policy_text = data.decode("utf-8")
                else:
                    raise HTTPException(503)
                self.policies[host] = (time.monotonic() + 3600, policy_text)
                policy = self.policies[host]
            if not allowed(policy[1], str(request.url)):
                raise HTTPException(403)
            robot = RobotFileParser()
            robot.parse(policy[1].splitlines())
            crawl_delay = robot.crawl_delay("IdeaGenerator") or 0
            if crawl_delay:
                self.blocked_until[host] = time.monotonic() + float(crawl_delay)
        for attempt in range(self.settings.retries + 1):
            status, headers, data = await self._download(request, host)
            if status == 403 and (
                headers.get("X-RateLimit-Remaining") == "0" or "Retry-After" in headers
            ):
                self.blocked_until[host] = time.monotonic() + 60
                raise HTTPException(429)
            if status == 429 or status >= 500:
                try:
                    delay = max(1.0, float(headers.get("Retry-After", 2**attempt)))
                except ValueError:
                    delay = 60.0
                self.blocked_until[host] = time.monotonic() + delay
                # Long server delays are returned, never bypassed or slept through.
                if delay > 2 or attempt == self.settings.retries:
                    raise HTTPException(429 if status == 429 else 503)
                await asyncio.sleep(delay)
                continue
            if not 200 <= status < 300:
                raise HTTPException(503)
            text = data.decode("utf-8")
            try:
                payload = json.loads(text)
            except ValueError:
                text = clean(text)
            else:
                if isinstance(payload, dict) and payload.get("backoff"):
                    self.blocked_until[host] = time.monotonic() + float(payload["backoff"])
                text = json.dumps(clean_json(payload), ensure_ascii=False)
            if len(text) > 65536:
                raise HTTPException(413)
            return FetchResponse(
                url=request.url, text=text, fetched_at=datetime.now(UTC), mock=False
            )
        raise HTTPException(503)

    async def _download(self, request: FetchRequest, host: str) -> tuple[int, httpx.Headers, bytes]:
        self.take_rate(host)
        addresses = await asyncio.to_thread(self.resolver, host)
        if not addresses or any(not ipaddress.ip_address(value).is_global for value in addresses):
            raise HTTPException(403)
        # Prefer IPv4 on Docker Desktop, which may resolve IPv6 without an IPv6
        # route. All candidates are still validated before choosing any target.
        addresses.sort(key=lambda value: (ipaddress.ip_address(value).version, value))
        # Pin the validated address, while TLS verifies the original hostname.
        # A second DNS lookup at connection time cannot substitute an internal IP.
        target = httpx.URL(str(request.url)).copy_with(host=addresses[0])
        async with self.client.stream(
            "GET",
            target,
            headers={
                "Host": host,
                "User-Agent": "IdeaGenerator-Step2/0.1",
                "Accept-Encoding": "identity",
            },
            extensions={"sni_hostname": host},
            follow_redirects=False,
        ) as response:
            chunks = bytearray()
            async for chunk in response.aiter_bytes():
                chunks.extend(chunk)
                if len(chunks) > self.settings.max_bytes:
                    raise HTTPException(413)
        return response.status_code, response.headers, bytes(chunks)

    def take_rate(self, host: str) -> None:
        now = time.monotonic()
        start, count = self.rates.get(host, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        limit = dict(self.settings.domain_limits).get(host, self.settings.per_minute)
        if count >= limit:
            raise HTTPException(429)
        self.rates[host] = (start, count + 1)
