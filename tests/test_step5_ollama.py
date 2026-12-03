"""Local Q8 adapter contract checks; mocked HTTP is never live-model acceptance."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from services.scorer.base import create_base_app
from services.scorer.ollama import OllamaQwen, OllamaSettings, TAG
from services.scorer.provider import PARAMETERS, Q8_DIGEST, Q8_SIZE, ModelUnavailable
from tests.test_step5_model import judgment, request

DIGEST = Q8_DIGEST


def responses(
    *, quantization: str = "Q8_0", digest: str = DIGEST,
    fail_chat: bool = False, disappear_after_load: bool = False,
    architecture: str = "qwen2",
) -> tuple[httpx.MockTransport, list[str]]:
    calls: list[str] = []

    def respond(query: httpx.Request) -> httpx.Response:
        calls.append(query.url.path)
        if query.url.path == "/api/show":
            assert json.loads(query.content)["model"] == TAG
            return httpx.Response(
                200,
                json={
                    "details": {
                        "format": "gguf",
                        "family": "qwen2",
                        "parameter_size": "3.1B",
                        "quantization_level": quantization,
                    },
                    "model_info": {
                        "general.architecture": architecture,
                        "general.parameter_count": PARAMETERS,
                    },
                },
            )
        if query.url.path == "/api/tags":
            models = [] if disappear_after_load and calls.count("/api/tags") > 1 else [
                {"name": TAG, "digest": digest, "size": Q8_SIZE}
            ]
            return httpx.Response(200, json={"models": models})
        if query.url.path == "/api/chat":
            if fail_chat:
                raise httpx.ReadTimeout("model timed out")
            body = json.loads(query.content)
            assert body["model"] == TAG
            if calls.count("/api/chat") == 1:
                assert body["format"] == "json"
            else:
                assert body["format"]["$defs"]["Abstention"]["properties"]["confidence"]["const"] == 0
                assert body["format"]["$defs"]["SupportedJudgment"]["properties"]["evidence_ids"]["minItems"] == 1
            assert body["options"]["num_ctx"] == 2048
            content = '{"ready":true}' if calls.count("/api/chat") == 1 else json.dumps(judgment())
            return httpx.Response(200, json={"message": {"content": content}, "eval_count": 24, "eval_duration": 1_000_000_000})
        return httpx.Response(404)

    return httpx.MockTransport(respond), calls


def test_exact_q8_identity_warmup_and_existing_score_boundary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.scorer.ollama.free_memory_bytes", lambda: 4 * 1024**3)
    transport, calls = responses()
    runtime = OllamaQwen(OllamaSettings(), transport)
    runtime.load()
    assert runtime.metadata["loaded"] is True
    assert runtime.metadata["digest"] == DIGEST
    with TestClient(create_base_app(runtime)) as client:
        assert client.get("/ready").status_code == 200
        result = client.post("/score", json=request().model_dump(mode="json"))
        assert result.status_code == 200
        assert result.json()["model"].endswith(":q8_0")
        assert result.json()["evidence_ids"] == judgment()["evidence_ids"]
    assert calls.count("/api/chat") == 2


@pytest.mark.parametrize(
    "quantization,digest,architecture",
    [
        ("Q4_K_M", DIGEST, "qwen2"),
        ("Q8_0", DIGEST[:-1] + "0", "qwen2"),
        ("Q8_0", DIGEST, "llama"),
    ],
)
def test_substitute_weight_is_rejected_before_inference(
    monkeypatch: pytest.MonkeyPatch, quantization: str, digest: str, architecture: str
) -> None:
    monkeypatch.setattr("services.scorer.ollama.free_memory_bytes", lambda: 4 * 1024**3)
    transport, calls = responses(quantization=quantization, digest=digest, architecture=architecture)
    runtime = OllamaQwen(OllamaSettings(), transport)
    with pytest.raises(ModelUnavailable):
        runtime.load()
    assert "/api/chat" not in calls
    runtime.close()


def test_timeout_fails_without_invented_score(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.scorer.ollama.free_memory_bytes", lambda: 4 * 1024**3)
    transport, _ = responses(fail_chat=True)
    runtime = OllamaQwen(OllamaSettings(), transport)
    with pytest.raises(ModelUnavailable, match="unavailable"):
        runtime.load()
    assert runtime.metadata["loaded"] is False
    runtime.close()


def test_only_local_ollama_origin_is_accepted() -> None:
    with pytest.raises(ValueError):
        OllamaSettings(endpoint="http://example.com:11434")
    with pytest.raises(ValueError):
        OllamaSettings(tag="qwen2.5:1.5b-instruct-q8_0")


def test_ready_fails_when_installed_model_disappears(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.scorer.ollama.free_memory_bytes", lambda: 4 * 1024**3)
    transport, _ = responses(disappear_after_load=True)
    runtime = OllamaQwen(OllamaSettings(), transport)
    runtime.load()
    with TestClient(create_base_app(runtime)) as client:
        result = client.get("/ready")
        assert result.status_code == 503
        assert result.json()["status"] == "unavailable"
