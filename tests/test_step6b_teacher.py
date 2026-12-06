"""Focused local checks for the saved Groq response and one-shot correction."""

import json
import inspect
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from jobs.training.groq_rate import (
    OUTPUT_CAP,
    EFFECTIVE_OUTPUT_CAP,
    check,
    classify_429,
    record,
    seconds,
)
from jobs.training.label_dataset import BASE, append, read, recover_full_checkpoints
from jobs.training.single_demand_pilot import FORMAT_EXAMPLE, make_payload
from jobs.training.section10_verdict import verify
from jobs.training.teacher_schema import (
    CompetitionJudgment,
    FeasibilityJudgment,
    TeacherJudgment,
    parse_teacher_response,
)
from tests.step6b_fixtures import synthetic_step6b  # noqa: F401

pytestmark = pytest.mark.usefixtures("synthetic_step6b")
SECTION_PROPOSAL = None


def source():
    saved = read(BASE / "pilot_responses.jsonl")[0]
    row = next(r for r in read(BASE / "candidates.jsonl") if r["example_id"] == saved["example_id"])
    return row, json.loads(saved["response"]["choices"][0]["message"]["content"])


def controlled_judgment(raw):
    return {
        k: raw[k]
        for k in (
            "score",
            "confidence",
            "evidence_ids",
            "reason",
            "abstained",
            "evidence_relevant",
            "relevance_reason",
        )
    } | {
        "supporting_quotes": [
            {"evidence_id": raw["evidence_ids"][0], "quote": raw["supporting_quotes"][0]}
        ]
    }


def test_saved_response_rejected_without_repair():
    row, raw = source()
    assert isinstance(raw["features"]["pain_source"], str)
    assert len(raw["gate_facts"]) == 3 and isinstance(raw["gate_facts"][0], str)
    assert isinstance(raw["supporting_quotes"][0], str)
    with pytest.raises(ValidationError):
        parse_teacher_response(row, json.dumps(raw))


def test_controlled_shape_passes_full_m10_and_exact_quote():
    row, raw = source()
    label = parse_teacher_response(row, json.dumps(controlled_judgment(raw)))
    assert label["score"] == 2 and label["confidence"] == 0.5
    assert label["features"] == {} and label["gate_facts"] == []
    assert label["supporting_quotes"][0]["quote"] in row["evidence"][0]["quote"]


def test_inexact_quote_and_unknown_id_rejected():
    row, raw = source()
    fixture = controlled_judgment(raw)
    fixture["supporting_quotes"][0]["quote"] = "This quotation was never supplied by the source."
    with pytest.raises(ValueError, match="inexact quote"):
        parse_teacher_response(row, json.dumps(fixture))
    fixture = controlled_judgment(raw)
    fixture["evidence_ids"] = ["invented#c0"]
    with pytest.raises(ValueError, match="invalid citation"):
        parse_teacher_response(row, json.dumps(fixture))


def test_legitimate_abstention_fixture():
    row, _ = source()
    fixture = {
        "score": None,
        "confidence": 0,
        "evidence_ids": [],
        "reason": "The supplied card does not establish demand for this idea.",
        "abstained": True,
        "supporting_quotes": [],
        "evidence_relevant": False,
        "relevance_reason": "There is no relevant demand evidence in this fixture.",
    }
    assert parse_teacher_response(row, json.dumps(fixture))["abstained"] is True


def test_json_object_request_and_rate_limit_headers(tmp_path):
    row, _ = source()
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    payload = make_payload(row, rubric)
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["reasoning_effort"] == "none"
    TeacherJudgment.model_validate(FORMAT_EXAMPLE)
    assert json.dumps(FORMAT_EXAMPLE) in payload["messages"][0]["content"]
    assert OUTPUT_CAP == 1024 and EFFECTIVE_OUTPUT_CAP == 1000
    assert payload["max_completion_tokens"] == EFFECTIVE_OUTPUT_CAP
    headers = {
        "Retry-After": "15.3",
        "x-ratelimit-remaining-requests": "24",
        "x-ratelimit-reset-tokens": "7.66s",
        "x-ratelimit-remaining-tokens": "100",
    }
    assert classify_429(headers, "output tokens per minute")["kind"] == "temporary_rate_limit"
    assert (
        classify_429(
            {"Retry-After": "3600", "x-ratelimit-remaining-requests": "0"}, "requests per day"
        )["kind"]
        == "daily_quota_exhausted"
    )
    assert seconds("2m59.56s") == pytest.approx(179.56)
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    path = tmp_path / "rate.json"
    record(path, headers, now=now)
    allowed, wait, _ = check(path, now=now)
    assert not allowed and wait >= 61


def test_rubric_corrections_share_the_full_run_prompt():
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    rows = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    sample = {
        x["dimension"]: x["example_id"]
        for x in json.loads((BASE / "quality_sample.json").read_text(encoding="utf8"))["examples"]
    }
    expected = {
        "competition": ("visible limitation", "documented search scope"),
        "differentiation": ("independent direct evidence", "one source"),
        "feasibility": ("hours_per_week", "laptop can host VMs"),
    }
    for dimension, phrases in expected.items():
        prompt = make_payload(rows[sample[dimension]], rubric)["messages"][0]["content"]
        assert all(phrase in prompt for phrase in phrases)
        assert rubric["version"] in prompt
    from jobs.training import label_dataset, representative_batch

    full_run_source = "".join(inspect.getsource(label_dataset.main).split())
    assert "payload=make_payload(row,rubric)" in full_run_source
    assert "parse_teacher_response_with_audit(row," in full_run_source
    batch_source = "".join(inspect.getsource(representative_batch.save_judgment).split())
    assert "parse_teacher_response_with_audit(row,raw)" in batch_source


def test_section10_ideas_are_excluded_and_unapproved(tmp_path):
    status = verify(path=SECTION_PROPOSAL, base=BASE)
    assert status["verdict_ideas"] == 12 and status["id_overlap"] == 0
    assert status["human_approval"] == "pending" and status["human_verdicts"] == 0
    entries = json.loads(SECTION_PROPOSAL.read_text(encoding="utf8"))
    entries[0]["idea"]["title"] = read(BASE / "candidates.jsonl")[0]["idea_title"]
    path = tmp_path / "overlap.json"
    path.write_text(json.dumps(entries), encoding="utf8")
    with pytest.raises(ValueError, match="overlaps"):
        verify(path=path, base=BASE)


def test_balanced_examples_and_dimension_specific_response_shapes():
    rubric = json.loads(Path("config/rubrics-step5.json").read_text(encoding="utf8"))
    rows = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    sample = {
        x["dimension"]: rows[x["example_id"]]
        for x in json.loads((BASE / "quality_sample.json").read_text(encoding="utf8"))["examples"]
    }
    for dimension, model in (
        ("demand_pain", TeacherJudgment),
        ("competition", CompetitionJudgment),
        ("feasibility", FeasibilityJudgment),
    ):
        system = make_payload(sample[dimension], rubric)["messages"][0]["content"]
        supported = json.loads(
            system.split("Supported example: ", 1)[1].split(". Abstention example: ", 1)[0]
        )
        abstention = json.loads(system.split("Abstention example: ", 1)[1].removesuffix("."))
        model.model_validate(supported)
        TeacherJudgment.model_validate(abstention)
        assert supported["score"] is not None and abstention["score"] is None
        assert "example-only#c0" in system and "never copy" in system
        if dimension == "demand_pain":
            assert "supporting_facts" not in supported
        if dimension == "competition":
            assert "profile_check" not in supported


def test_full_checkpoint_recovery_is_local_and_idempotent(tmp_path):
    saved = read(BASE / "single_demand_json_object_response.jsonl")[0]
    rows = {r["example_id"]: r for r in read(BASE / "candidates.jsonl")}
    valid_id = saved["example_id"]
    uncertain_id = next(i for i in rows if i != valid_id)
    append(tmp_path / "full_attempts.jsonl", {"example_id": valid_id})
    append(tmp_path / "full_attempts.jsonl", {"example_id": uncertain_id})
    append(
        tmp_path / "full_responses.jsonl", {"example_id": valid_id, "response": saved["response"]}
    )
    assert recover_full_checkpoints(tmp_path, rows) == 1
    assert len(read(tmp_path / "draft_labels.jsonl")) == 1
    assert len(read(tmp_path / "rubric_quarantine.jsonl")) == 1
    assert recover_full_checkpoints(tmp_path, rows) == 0
    assert len(read(tmp_path / "draft_labels.jsonl")) == 1
    assert len(read(tmp_path / "rubric_quarantine.jsonl")) == 1
