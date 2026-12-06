"""Controlled provider fixtures only. These tests never claim real Qwen inference."""

import json
import threading
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from services.scorer.base import create_base_app, parse_score
from services.scorer.provider import ModelSettings, ModelUnavailable, NativeQwen
from shared.decision import BaseScoreRequest
from tests.test_verdict_engine import decision_input


def request() -> BaseScoreRequest:
    data = decision_input()
    return BaseScoreRequest(
        profile=data.profile,
        idea=data.idea,
        evidence=data.evidence.items,
        features={"available_team_person_hours": 240},
        dimension="demand_pain",
        rubric_version="demand_pain@step5.v1",
    )


def judgment() -> dict[str, object]:
    item = request().evidence[0]
    return {
        "score": 3.5,
        "confidence": 0.8,
        "evidence_ids": [item.evidence_id],
        "reason": f"{item.evidence_id}: observed missing offline export.",
        "quotes": {item.evidence_id: item.quote},
    }


@pytest.mark.parametrize(
    "setting",
    [
        {"dtype": "float32"},
        {"dtype": "float16"},
        {"quantization": "4bit"},
        {"name": "other/model"},
        {"revision": "main"},
        {"context": 4096},
        {"device": "auto"},
    ],
)
def test_forbidden_model_substitutions(setting: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        ModelSettings(**setting)  # type: ignore[arg-type]


def test_ram_guard_runs_before_imports_or_download(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.scorer.provider.free_memory_bytes", lambda: 2 * 1024**3)
    with pytest.raises(ModelUnavailable, match="8 GiB"):
        NativeQwen(ModelSettings()).load()


def test_windows_memory_probe_is_safe_with_non_windows_type_stubs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.scorer import provider

    expected = 2 * 1024**3

    def memory_status(pointer: object) -> int:
        setattr(getattr(pointer, "_obj"), "available", expected)
        return 1

    monkeypatch.setattr(provider, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(
        provider.ctypes,
        "windll",
        SimpleNamespace(kernel32=SimpleNamespace(GlobalMemoryStatusEx=memory_status)),
        raising=False,
    )
    assert provider.free_memory_bytes() == expected


def test_score_quotes_and_canonical_features() -> None:
    score = parse_score(json.dumps(judgment()), request())
    assert score.score == 3.5 and not score.mock and "bf16-base" in score.model
    assert score.features == request().features


@pytest.mark.parametrize(
    "change",
    [
        {"score": float("nan")},
        {"confidence": 1.1},
        {"score": -1},
        {"verdict": "GO"},
        {"quotes": {"doc_0#c0": "This quote was invented"}},
        {"evidence_ids": ["fake#c0"]},
        {"reason": "No supporting citation in rationale"},
        {"evidence_ids": ["doc_0#c0", "doc_0#c0"]},
        {"score": None, "confidence": 0.7},
    ],
)
def test_invalid_model_output_is_rejected(change: dict[str, object]) -> None:
    with pytest.raises((ValueError, ValidationError)):
        parse_score(json.dumps(judgment() | change), request())


class ControlledProvider(NativeQwen):
    def __init__(self, outputs: list[str]) -> None:
        super().__init__(ModelSettings())
        self.outputs = outputs
        self.calls = 0

    def generate(
        self, system: str, payload: dict[str, object], cancelled: threading.Event | None = None
    ) -> str:
        self.calls += 1
        return self.outputs.pop(0)


def test_one_retry_then_validated_result() -> None:
    provider = ControlledProvider(["not JSON", json.dumps(judgment())])
    with TestClient(create_base_app(provider)) as client:
        response = client.post("/score", json=request().model_dump(mode="json"))
        assert response.status_code == 200 and provider.calls == 2


def test_two_invalid_outputs_fail_without_scores() -> None:
    provider = ControlledProvider(["not JSON", "{}"])
    with TestClient(create_base_app(provider)) as client:
        response = client.post("/score", json=request().model_dump(mode="json"))
        assert response.status_code == 502 and provider.calls == 2
        assert "score" not in response.json()
        attempts = response.json()["model_attempts"]
        assert len(attempts) == 2 and attempts[1]["retry"]
        assert all(item["input_tokens"] is None for item in attempts)


@pytest.mark.parametrize("task", ["ideator", "gap_analyst", "skeptic"])
def test_generation_requires_the_task_schema_and_keeps_quote_validation(task: str) -> None:
    body = request()
    item = body.evidence[0]
    candidate = {
        "title": "Campus planner",
        "target_users": "University students",
        "problem": item.quote,
        "solution": "A planner with offline export.",
        "differentiation": "Works without an account.",
        "assumptions": "Students control their files.",
        "evidence_ids": [item.evidence_id],
    }
    if task == "skeptic":
        invalid = {"candidate": candidate, "objection": None}
        valid = {"candidate": None, "objection": None}
    else:
        invalid = {
            "candidate": candidate | {"problem": "Invented problem statement"},
            "objection": None,
        }
        valid = {"candidate": candidate, "objection": None}
    provider = ControlledProvider([json.dumps(invalid), json.dumps(valid)])
    with TestClient(create_base_app(provider)) as client:
        response = client.post(
            "/generate",
            json={
                "task": task,
                "context": body.model_dump(mode="json", exclude={"dimension", "rubric_version"}),
            },
        )
        assert response.status_code == 200 and provider.calls == 2
        assert response.json()["candidate"] == valid["candidate"]
        assert [item["valid_output"] for item in response.json()["model_attempts"]] == [False, True]


def test_offline_and_missing_evidence_are_distinct() -> None:
    with TestClient(create_base_app()) as client:
        assert client.get("/ready").status_code == 503
        assert client.post("/score", json=request().model_dump(mode="json")).status_code == 503
        body = request().model_copy(update={"evidence": []})
        result = client.post("/score", json=body.model_dump(mode="json"))
        assert result.status_code == 200 and result.json()["abstained"]
        assert result.json()["model"] == "evidence-check@v1:model-not-invoked"


def test_model_queue_has_backpressure() -> None:
    provider = NativeQwen(ModelSettings())
    provider.model = object()
    for _ in range(4):
        assert provider.slots.acquire(blocking=False)
    with pytest.raises(ModelUnavailable, match="queue is full"):
        provider.generate("", {})
