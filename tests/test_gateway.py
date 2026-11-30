"""The gateway must distinguish liveness from actual upstream readiness."""

import httpx
import pytest
from fastapi.testclient import TestClient

from services.gateway.app import create_app


def test_health_does_not_require_upstream() -> None:
    def offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("private connection details", request=request)

    with TestClient(create_app(transport=httpx.MockTransport(offline))) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": "gateway"}
        assert response.headers["X-Request-ID"]
        ready = client.get("/ready")
        assert ready.status_code == 503
        assert "private connection" not in ready.text


@pytest.mark.parametrize("status", [200, 302, 500])
def test_ready_uses_configured_profile_service(status: int) -> None:
    def upstream(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://profile.internal:9000/ready"
        return httpx.Response(status)

    with TestClient(create_app("http://profile.internal:9000", httpx.MockTransport(upstream))) as c:
        assert c.get("/ready").status_code == (200 if status == 200 else 503)


@pytest.mark.parametrize("url", ["file:///tmp/data", "http://user:pass@host", "http://host/path"])
def test_rejects_invalid_service_origin(url: str) -> None:
    with pytest.raises(ValueError):
        create_app(url)


def test_unknown_route_returns_safe_error() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/not-a-route")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"
        assert response.json()["request_id"] == response.headers["X-Request-ID"]
