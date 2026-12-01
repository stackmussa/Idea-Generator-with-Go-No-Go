"""Bound request bodies and per-process client traffic without trusting proxy headers."""

import time
from collections import OrderedDict

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from shared.api import error_response


class RequestLimits:
    def __init__(self, app: ASGIApp, max_body: int = 65536, limit: int = 120) -> None:
        if max_body < 1 or limit < 1:
            raise ValueError("Gateway request limits must be positive")
        self.app, self.max_body, self.limit = app, max_body, limit
        self.buckets: OrderedDict[str, tuple[float, int]] = OrderedDict()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        if request.url.path.startswith(
            ("/auth", "/profile", "/ideas", "/discover", "/validate", "/runs", "/niches")
        ):
            ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            start, count = self.buckets.pop(ip, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            self.buckets[ip] = (start, count + 1)
            if len(self.buckets) > 4096:
                self.buckets.popitem(last=False)
            if count >= self.limit:
                response = error_response(request, 429, "rate_limited", "Too many requests")
                response.headers["Retry-After"] = "60"
                await response(scope, receive, send)
                return
        length = request.headers.get("content-length")
        if length is not None:
            try:
                size = int(length)
                if size < 0:
                    raise ValueError
            except ValueError:
                await error_response(request, 400, "http_error", "Invalid content length")(
                    scope, receive, send
                )
                return
            if size > self.max_body:
                await error_response(request, 413, "request_too_large", "Request is too large")(
                    scope, receive, send
                )
                return
        received = 0

        async def bounded_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body:
                    raise HTTPException(413)
            return message

        await self.app(scope, bounded_receive, send)
