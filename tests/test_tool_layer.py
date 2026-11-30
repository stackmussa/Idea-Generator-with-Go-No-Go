import asyncio

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from services.tool_layer.app import create_app
from services.tool_layer.service import Fetcher, Settings
from shared.tool_contracts import FetchRequest


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://example.com:444",
        "https://evil.example.com",
        "https://example.com.evil.org",
        "https://127.0.0.1",
        "https://user:pass@example.com",
        "https://example.com/#fragment",
    ],
)
def test_allow_list_denies_unsafe_targets(url: str) -> None:
    with TestClient(create_app()) as client:
        assert client.post("/fetch", json={"url": url}).status_code == 403


def test_mock_contract_and_rate_limit() -> None:
    with TestClient(create_app(Settings(per_minute=1))) as client:
        assert client.get("/ready").status_code == 200
        response = client.post("/fetch", json={"url": "https://example.com/demo"})
        assert response.status_code == 200 and response.json()["mock"] is True
        assert client.post("/fetch", json={"url": "https://example.com/demo"}).status_code == 429


@pytest.mark.parametrize(
    "addresses", [["127.0.0.1"], ["169.254.169.254"], ["::1"], ["93.184.216.34", "10.0.0.1"], []]
)
def test_live_rejects_private_and_mixed_dns(addresses: list[str]) -> None:
    async def check() -> None:
        async with httpx.AsyncClient() as client:
            fetcher = Fetcher(Settings(mode="live"), client, lambda host: addresses)
            with pytest.raises(HTTPException) as exc:
                await fetcher.fetch(FetchRequest(url="https://example.com/demo"))
            assert exc.value.status_code == 403

    asyncio.run(check())


@pytest.mark.parametrize(
    "mode,status", [("success", 200), ("redirect", 503), ("timeout", 504), ("oversize", 413)]
)
def test_live_pins_ip_preserves_tls_host_and_bounds_errors(mode: str, status: int) -> None:
    async def check() -> None:
        def remote(request: httpx.Request) -> httpx.Response:
            assert request.url.host == "93.184.216.34"
            assert request.headers["Host"] == "example.com"
            assert request.extensions["sni_hostname"] == "example.com"
            if mode == "timeout":
                raise httpx.ReadTimeout("private target details")
            return httpx.Response(
                302 if mode == "redirect" else 200,
                content=b"x" * (100 if mode == "oversize" else 3),
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(remote)) as client:
            fetcher = Fetcher(
                Settings(mode="live", max_bytes=10), client, lambda host: ["93.184.216.34"]
            )
            if status == 200:
                assert (await fetcher.fetch(FetchRequest(url="https://example.com"))).mock is False
            else:
                with pytest.raises(HTTPException) as exc:
                    await fetcher.fetch(FetchRequest(url="https://example.com"))
                assert exc.value.status_code == status

    asyncio.run(check())
