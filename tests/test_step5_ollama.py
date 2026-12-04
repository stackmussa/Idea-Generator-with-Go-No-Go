"""Local Q8 adapter contract checks; mocked HTTP is never live-model acceptance."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from services.scorer.base import CandidateSelection, candidate_from_selection, create_base_app, local_judgment
from services.scorer.ollama import OllamaQwen, OllamaSettings, TAG
from services.scorer.provider import PARAMETERS, Q8_DIGEST, Q8_SIZE, ModelUnavailable
from tests.test_step5_model import judgment, request

DIGEST = Q8_DIGEST


def responses(
    *, quantization: str = "Q8_0", digest: str = DIGEST,
    fail_chat: bool = False, disappear_after_load: bool = False,
    architecture: str = "qwen2",
    score_value: float = 3.5,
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
                properties = body["format"]["properties"]
                assert "has_support" in body["format"]["required"]
                assert "sources" in body["format"]["required"]
                assert "quote" in body["format"]["required"]
                assert "confidence" in body["format"]["required"]
                assert "gate" not in properties
                payload = json.loads(body["messages"][1]["content"])
                assert list(payload)[:4] == ["idea", "profile", "features", "evidence"]
            assert body["options"]["num_ctx"] == 2048
            content = '{"ready":true}' if calls.count("/api/chat") == 1 else json.dumps({
                "sources": ["E1"], "reason": "A user reports missing offline export.",
                "quote": request().evidence[0].quote, "score": score_value, "confidence": 0.8,
            })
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
        assert request().evidence[0].evidence_id in result.json()["reason"]
    assert calls.count("/api/chat") == 2


def test_repeated_unsupported_high_demand_abstains_without_a_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("services.scorer.ollama.free_memory_bytes", lambda: 4 * 1024**3)
    transport, calls = responses(score_value=5.0)
    runtime = OllamaQwen(OllamaSettings(), transport)
    runtime.load()
    with TestClient(create_base_app(runtime)) as client:
        response = client.post("/score", json=request().model_dump(mode="json"))
    assert response.status_code == 200
    result = response.json()
    assert result["score"] is None and result["abstained"] is True
    assert result["evidence_ids"] == [] and result["confidence"] == 0
    assert "independent citations" in result["reason"]
    assert calls.count("/api/chat") == 3


@pytest.mark.parametrize(
    "edits",
    [
        {"reason": "E2 describes a need."},
        {"sources": ["E2"]},
        {"score": 5.0},
        {"gate": "Invented blocker"},
    ],
)
def test_short_references_preserve_rationale_and_exact_quotation_checks(
    edits: dict[str, object],
) -> None:
    body = request()
    evidence = body.evidence[0]
    output = {"sources": ["E1"], "reason": "A user reports missing offline export.",
              "quote": evidence.quote, "score": 3.5, "confidence": 0.8} | edits
    with pytest.raises(ValueError):
        local_judgment(json.dumps(output), body, "fixture", {"E1": evidence.evidence_id})


def test_candidate_problem_is_copied_from_the_selected_cited_excerpt() -> None:
    item = request().evidence[0]
    sources = {"E1": (item.evidence_id, item.quote)}
    selection = CandidateSelection(
        title="Portable course planner", target_users="Students", problem_source="E1",
        solution="Export local study notes", differentiation="Offline export",
        assumptions="Users control the files", evidence_ids=["E1"],
    )
    candidate = candidate_from_selection(selection, sources)
    assert candidate.problem == item.quote and candidate.evidence_ids == [item.evidence_id]
    with pytest.raises(ValueError, match="must be cited"):
        candidate_from_selection(selection.model_copy(update={"problem_source": "E2"}), sources)


def test_missing_model_quote_is_copied_from_the_cited_document() -> None:
    body = request()
    result = local_judgment(
        json.dumps({
            "has_support": True,
            "reason": "A user reports missing offline export.",
            "sources": ["E1"],
            "quote": None,
            "score": 3.5,
            "confidence": 0.8,
        }),
        body, "fixture", {"E1": body.evidence[0].evidence_id},
    )
    assert result.evidence_ids == [body.evidence[0].evidence_id]
    assert result.score == 3.5


def test_inexact_model_quote_is_replaced_by_canonical_source_text() -> None:
    body = request()
    result = local_judgment(
        json.dumps({
            "has_support": True,
            "reason": "A user reports missing offline export.",
            "sources": ["E1"],
            "quote": "Fabricated text not in the supplied source.",
            "score": 3.5,
            "confidence": 0.8,
        }),
        body, "fixture", {"E1": body.evidence[0].evidence_id},
    )
    assert result.score == 3.5
    assert result.evidence_ids == [body.evidence[0].evidence_id]


def test_local_reference_in_reason_resolves_to_canonical_citation() -> None:
    body = request()
    result = local_judgment(
        json.dumps({
            "has_support": True,
            "reason": "E1 reports missing offline export.",
            "sources": ["E1"],
            "quote": None,
            "score": 3.5,
            "confidence": 0.8,
        }),
        body, "fixture", {"E1": body.evidence[0].evidence_id},
    )
    assert "E1" not in result.reason
    assert body.evidence[0].evidence_id in result.reason


def test_one_cited_document_caps_model_confidence() -> None:
    body = request()
    result = local_judgment(
        json.dumps({
            "has_support": True,
            "reason": "A user reports missing offline export.",
            "sources": ["E1"],
            "quote": None,
            "score": 3.5,
            "confidence": 1.0,
        }),
        body, "fixture", {"E1": body.evidence[0].evidence_id},
    )
    assert result.confidence == 0.5
    assert "Confidence capped" in result.reason


def test_competition_cannot_claim_room_from_a_matching_product_alone() -> None:
    body = request()
    direct = body.evidence[0].model_copy(update={
        "quote": "Dictate is an iPhone dictation keyboard that cleans up text on-device."
    })
    body = body.model_copy(update={
        "dimension": "competition", "rubric_version": "competition@step5.v1",
        "evidence": [direct],
    })
    output = {
        "has_support": True,
        "reason": "Dictate is a directly comparable keyboard.",
        "sources": ["E1"], "quote": None, "score": 3.0, "confidence": 0.7,
    }
    with pytest.raises(ValueError, match="cited limitation"):
        local_judgment(json.dumps(output), body, "fixture", {"E1": direct.evidence_id})
    assert local_judgment(
        json.dumps(output | {"score": 0.0}), body, "fixture", {"E1": direct.evidence_id}
    ).score == 0.0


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
