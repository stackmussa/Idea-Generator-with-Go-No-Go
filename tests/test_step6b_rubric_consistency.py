"""Focused, offline checks for rubric consistency and bounded-batch isolation."""

import json

import pytest

from jobs.training.label_dataset import BASE, read
from jobs.training.replay_rubric_quality import replay
from jobs.training.replay_representative import replay as replay_representative
from jobs.training.representative_batch import load_plan, save_judgment
from jobs.training.rubric_consistency import check_rubric_consistency
from jobs.training.teacher_schema import TeacherJudgment, parse_teacher_response
from tests.step6b_fixtures import synthetic_step6b  # noqa: F401

pytestmark = pytest.mark.usefixtures("synthetic_step6b")


def saved(dimension, source="rubric_retest_responses.jsonl"):
    response = next(x for x in read(BASE / source) if x["dimension"] == dimension)
    row = next(
        x for x in read(BASE / "candidates.jsonl") if x["example_id"] == response["example_id"]
    )
    judgment = TeacherJudgment.model_validate(
        json.loads(response["response"]["choices"][0]["message"]["content"])
    )
    return row, judgment, response["response"]


def test_saved_responses_quarantined_for_rubric_reasons():
    result = replay(BASE, write=False)
    assert result["replayed"] == 4 and result["quarantined"] == 4
    reasons = [x["reason"] for x in result["quarantined_records"]]
    assert any("contradicts admitted missing limitation" in x for x in reasons)
    assert sum("laptop option" in x for x in reasons) == 2


def test_competition_condition_requires_a_real_limitation_quote():
    row, judgment, _ = saved("competition")
    with pytest.raises(ValueError, match="missing limitation"):
        check_rubric_consistency(row, judgment, require_structured=False)
    with pytest.raises(ValueError, match="validation error"):
        parse_teacher_response(row, json.dumps(judgment.model_dump()))
    controlled = judgment.model_dump()
    controlled["reason"] = "A direct alternative is documented for this idea."
    controlled["supporting_facts"] = [
        {
            "fact_id": "f1",
            "evidence_id": controlled["evidence_ids"][0],
            "quote": controlled["supporting_quotes"][0]["quote"],
            "statement": "Lunacy is an alternative on Android.",
            "requirement_status": "context",
        }
    ]
    controlled["rubric_conditions"] = [
        {"condition": "documented_alternative", "supported": True, "fact_ids": ["f1"]},
        {"condition": "visible_limitation", "supported": True, "fact_ids": ["f1"]},
    ]
    with pytest.raises(ValueError, match="no quoted visible limitation"):
        check_rubric_consistency(row, controlled)


def test_feasibility_rejects_optional_hardware_as_blocker():
    row, judgment, _ = saved("feasibility")
    with pytest.raises(ValueError, match="laptop option"):
        check_rubric_consistency(row, judgment, require_structured=False)
    controlled = judgment.model_dump()
    controlled["reason"] = "The project has a major resource mismatch for this student."
    with pytest.raises(ValueError, match="missing or duplicate supporting facts"):
        check_rubric_consistency(row, controlled)
    controlled["supporting_facts"] = [
        {
            "fact_id": "f1",
            "evidence_id": controlled["evidence_ids"][0],
            "quote": controlled["supporting_quotes"][1]["quote"],
            "statement": "A production home server is an optional configuration.",
            "requirement_status": "mandatory",
        }
    ]
    controlled["rubric_conditions"] = [
        {"condition": "major_resource_mismatch", "supported": True, "fact_ids": ["f1"]}
    ]
    controlled["profile_check"] = {"hours_total": 60, "team_size": 1, "compute": "laptop"}
    with pytest.raises(ValueError, match="optional deployment"):
        check_rubric_consistency(row, controlled)


def test_batch_quarantines_invalid_response_and_saves_valid_draft(tmp_path):
    comp_row, _, comp_response = saved("competition")
    demand = read(BASE / "single_demand_json_object_response.jsonl")[0]
    demand_row = next(
        x for x in read(BASE / "candidates.jsonl") if x["example_id"] == demand["example_id"]
    )
    validation = tmp_path / "validation.jsonl"
    drafts = tmp_path / "drafts.jsonl"
    quarantine = tmp_path / "quarantine.jsonl"
    assert (
        save_judgment(
            comp_row, comp_response, comp_response.get("usage", {}), validation, drafts, quarantine
        )
        == "quarantined"
    )
    assert (
        save_judgment(
            demand_row,
            demand["response"],
            demand["response"].get("usage", {}),
            validation,
            drafts,
            quarantine,
        )
        == "draft"
    )
    assert len(read(quarantine)) == 1 and len(read(drafts)) == 1
    assert read(quarantine)[0]["resolution"] == "human_correction_or_evidence_backed_abstention"


def test_representative_plan_is_bounded_and_split_safe():
    plan = load_plan()
    examples = plan["examples"]
    manifest = json.loads((BASE / "split_manifest.json").read_text(encoding="utf8"))
    eligible = set(manifest["training_ideas"] + manifest["validation_ideas"])
    assert len(examples) == 18 and len({x["idea_id"] for x in examples}) == 18
    assert {x["idea_id"] for x in examples} <= eligible
    assert not {x["idea_id"] for x in examples} & set(manifest["verdict_ideas_excluded"])
    assert sum(x["idea_id"] in manifest["validation_ideas"] for x in examples) == 4
    assert sum(x["evidence_supplied"] for x in examples) == 14
    assert {
        d: sum(x["dimension"] == d for x in examples)
        for d in (
            "competition",
            "demand_pain",
            "differentiation",
            "feasibility",
            "risk",
            "learning",
        )
    } == {
        d: 3
        for d in (
            "competition",
            "demand_pain",
            "differentiation",
            "feasibility",
            "risk",
            "learning",
        )
    }


def test_replay_recovers_only_complete_numerical_judgments():
    report = replay_representative(BASE, write=False)
    assert report["saved_responses"] == 18
    assert report["recoverable_numerical_drafts"] == 7
    assert report["valid_abstentions_without_evidence"] == 4
    assert report["evidence_bearing_abstentions_for_human_review"] == 2
    assert report["remaining_quarantined"] == 5
    assert all(
        x["ignored_fields"] == ["supporting_facts", "rubric_conditions", "profile_check"]
        for x in report["recovered_examples"]
    )


def test_competition_limitation_phrase_is_not_false_negative():
    source = read(BASE / "representative_18_responses.jsonl")
    saved = next(
        x
        for x in source
        if x["example_id"].endswith(":competition")
        and "supporting_facts" in json.loads(x["response"]["choices"][0]["message"]["content"])
    )
    row = next(x for x in read(BASE / "candidates.jsonl") if x["example_id"] == saved["example_id"])
    raw = json.loads(saved["response"]["choices"][0]["message"]["content"])
    # The actual quotation documents incomplete feature parity; no missing-limitation claim.
    check_rubric_consistency(row, raw, require_structured=False)
    with pytest.raises(ValueError, match="unsupported rubric condition: visible_limitation"):
        parse_teacher_response(row, json.dumps(raw))  # Still lacks the complete audit contract.
