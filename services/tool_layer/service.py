"""Bounded HTTPS access. No redirects, proxy inheritance or private IP access."""

import asyncio
import ipaddress
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException

from shared.tool_contracts import FetchRequest, FetchResponse


@dataclass(frozen=True)
class Settings:
    mode: str = "mock"
    domains: tuple[str, ...] = ("example.com",)
    timeout: float = 3.0
    per_minute: int = 10
    max_bytes: int = 65536

    def __post_init__(self) -> None:
        if self.mode not in {"mock", "live"} or not 0 < self.timeout <= 10:
            raise ValueError("Invalid tool mode or timeout")
        if not 1 <= self.per_minute <= 1000 or not 1 <= self.max_bytes <= 65536:
            raise ValueError("Invalid tool request limits")
        if not self.domains or len(self.domains) > 100:
            raise ValueError("An explicit bounded domain allow-list is required")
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
        now = time.monotonic()
        start, count = self.rates.get(host, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        self.rates[host] = (start, count + 1)
        if count >= self.settings.per_minute:
            raise HTTPException(429)
        if self.settings.mode == "mock":
            return FetchResponse(
                url=request.url,
                text="Synthetic Step 2 tool response; not public evidence.",
                fetched_at=datetime.now(UTC),
                mock=True,
            )
        try:
            return await asyncio.wait_for(self._live(request, host), timeout=self.settings.timeout)
        except (TimeoutError, httpx.TimeoutException):
            raise HTTPException(504) from None
        except (OSError, httpx.HTTPError, UnicodeError):
            raise HTTPException(503) from None

    async def _live(self, request: FetchRequest, host: str) -> FetchResponse:
        addresses = await asyncio.to_thread(self.resolver, host)
        if not addresses or any(not ipaddress.ip_address(value).is_global for value in addresses):
            raise HTTPException(403)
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
            if not 200 <= response.status_code < 300:
                raise HTTPException(503)
            chunks = bytearray()
            async for chunk in response.aiter_bytes():
                chunks.extend(chunk)
                if len(chunks) > self.settings.max_bytes:
                    raise HTTPException(413)
        return FetchResponse(
            url=request.url, text=chunks.decode("utf-8"), fetched_at=datetime.now(UTC), mock=False
        )
