from datetime import UTC, datetime, date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from services.verdict_engine.engine import decide
from shared.contracts import IdeaInput, StudentProfileResponse
from shared.decision import DIMENSIONS, DecisionInput, EvidenceSnapshot, GateInputs, Objection
from shared.evidence import EvidenceItem, IdeaCard
from shared.scoring import DimensionScore


def decision_input() -> DecisionInput:
    cards = [
        IdeaCard(
            id=f"doc_{i}",
            name=f"Independent product {i}",
            summary="Study planner",
            problem="Missing export",
            customer="Students",
            source="github" if i < 2 else "hackernews",
            url=f"https://{'github.com' if i < 2 else 'news.ycombinator.com'}/item/{i}",
            published_at=date(2026, 1, 1),
            fetched_at=datetime.now(UTC),
            niche_tags=[],
            text=[
                "Research teams report missing offline export in the campus planning tool.",
                "A developer describes spreadsheet synchronization delays during field studies.",
                "Students ask for portable schedules because their internet connection is unreliable.",
            ][i],
        )
        for i in range(3)
    ]
    evidence = [
        EvidenceItem(
            evidence_id=f"{c.id}#c0",
            card_id=c.id,
            quote=c.text,
            source=c.source,
            url=c.url,
            retrieved_at=c.fetched_at,
            synthetic=False,
        )
        for c in cards
    ]
    profile = StudentProfileResponse(
        user_id=uuid4(),
        skills=["Python"],
        interests=["learning"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        compute="laptop",
        goal="portfolio",
        profile_version=1,
        updated_at=datetime.now(UTC),
    )
    values = [3.5, 2, 3, 4, 3.5, 4.5]
    scores = [
        DimensionScore(
            dimension=d,
            score=v,
            confidence=0.8,
            evidence_ids=[evidence[0].evidence_id],
            features={},
            reason="Supported fixture",
            rubric_version=f"{d}@test",
            model="controlled-test",
            mock=False,
            abstained=False,
        )
        for d, v in zip(DIMENSIONS, values, strict=True)
    ]
    return DecisionInput(
        profile=profile,
        idea=IdeaInput(title="Study planner", text="Offline export for students"),
        evidence=EvidenceSnapshot(
            items=evidence, cards=cards, corpus_revision="a" * 64, as_of=date(2026, 12, 1)
        ),
        gates=GateInputs(
            independent_sources=3,
            platforms=["github", "hackernews"],
            source_ids=[c.id for c in cards],
            estimated_hours=100,
            effort_basis="Reviewed test estimate",
            risk_blocker=None,
            risk_assessed=True,
            duplicate_product=None,
            duplicate_assessed=True,
            evidence_ids=[e.evidence_id for e in evidence],
            policy_version="controlled-fixture",
        ),
        scores=scores,
    )


def test_official_example_and_sensitivity() -> None:
    body = decision_input()
    result = decide(body)
    assert result.score == 70.5 and result.verdict == "GO"
    assert result.confidence == pytest.approx(0.74)
    assert result.stability == "BORDERLINE" and len(result.sensitivity) == 14
    changed = next(s for s in result.sensitivity if s.change.startswith("feasibility weight x0.8"))
    assert changed.verdict == "PIVOT" and changed.score == pytest.approx(69.8666666667)
    assert decide(body) == result


def test_confidence_floor_and_dimension_floor_are_inclusive() -> None:
    body = decision_input()
    for score in body.scores:
        score.score = 5
        score.confidence = (0.5 - 0.3 * 3 / 5) / 0.7
    body.scores[0].score = 1.5
    assert decide(body).verdict == "GO"
    for score in body.scores:
        score.confidence -= 0.00001
    assert decide(body).verdict == "INSUFFICIENT_EVIDENCE"


def test_least_confident_dimension_is_perturbed_not_weakest_score() -> None:
    body = decision_input()
    body.scores[5].confidence = 0.7
    cases = decide(body).sensitivity
    assert {case.change for case in cases if case.change.startswith("Least-confident")} == {
        "Least-confident learning score -1",
        "Least-confident learning score +1",
    }


@pytest.mark.parametrize(
    "field,value", [("score", float("nan")), ("score", 5.1), ("confidence", float("inf"))]
)
def test_invalid_dimension_numbers_are_rejected(field: str, value: float) -> None:
    body = decision_input()
    body.scores[0] = body.scores[0].model_copy(update={field: value})
    with pytest.raises(ValidationError):
        decide(body)


@pytest.mark.parametrize(
    "gate,value,expected",
    [
        ("estimated_hours", 241, "NO-GO"),
        ("estimated_hours", None, "INSUFFICIENT_EVIDENCE"),
        ("risk_blocker", "Evidence-backed safety blocker", "NO-GO"),
        ("risk_assessed", False, "INSUFFICIENT_EVIDENCE"),
        ("duplicate_assessed", False, "INSUFFICIENT_EVIDENCE"),
    ],
)
def test_gate_failures_and_unknowns(gate: str, value: object, expected: str) -> None:
    body = decision_input()
    body.gates = GateInputs.model_validate(body.gates.model_dump() | {gate: value})
    result = decide(body)
    assert result.verdict == expected and result.score is None
    assert result.stability == "NOT_ASSESSED"


def test_evidence_precedes_other_gates() -> None:
    body = decision_input()
    body.gates.independent_sources = 2
    body.gates.source_ids = body.gates.source_ids[:2]
    body.evidence.items = body.evidence.items[:2]
    body.evidence.cards = body.evidence.cards[:2]
    body.gates.platforms = ["github"]
    body.gates.evidence_ids = body.gates.evidence_ids[:2]
    body.gates.estimated_hours = 999
    result = decide(body)
    assert result.verdict == "INSUFFICIENT_EVIDENCE"
    assert result.gates[1].status == "not_assessed"


@pytest.mark.parametrize("value,expected", [(2.99, "NO-GO"), (3, "GO")])
def test_duplicate_exception(value: float, expected: str) -> None:
    body = decision_input()
    body.gates.duplicate_product = "Named product"
    body.scores[2].score = value
    assert decide(body).verdict == expected


@pytest.mark.parametrize(
    "score,expected", [(2.4999, "NO-GO"), (2.5, "PIVOT"), (3.4999, "PIVOT"), (3.5, "GO")]
)
def test_exact_score_boundaries(score: float, expected: str) -> None:
    body = decision_input()
    for s in body.scores:
        s.score = score
    assert decide(body).verdict == expected


def test_floor_excludes_learning_and_has_score_precedence() -> None:
    body = decision_input()
    for s in body.scores:
        s.score = 5
    body.scores[5].score = 0
    assert decide(body).verdict == "GO"
    body.scores[0].score = 1.49
    assert decide(body).verdict == "PIVOT"
    for s in body.scores:
        s.score = 0
    assert decide(body).verdict == "NO-GO"


def test_missing_or_mock_scores_never_become_a_live_verdict() -> None:
    body = decision_input()
    body.scores[0].mock = True
    assert decide(body).verdict == "INSUFFICIENT_EVIDENCE"
    with pytest.raises(ValidationError):
        DecisionInput.model_validate(body.model_dump() | {"scores": body.scores[:5]})


def test_objections_are_extractive_deduplicated_and_capped() -> None:
    body = decision_input()
    item = body.evidence.items[0]
    objection = Objection(
        dimension="demand_pain", claim=item.quote, quote=item.quote, evidence_id=item.evidence_id
    )
    body.objections = [
        objection,
        objection,
        objection.model_copy(update={"claim": "Unsupported invented claim"}),
    ]
    result = decide(body)
    assert len(result.adjustments) == 1
    assert result.scores[0].score == 3 and result.original_scores[0].score == 3.5
    assert result.scores[0].confidence == pytest.approx(0.7)


def test_whatif_is_a_hypothesis_not_a_saved_score_upgrade() -> None:
    body = decision_input()
    for s in body.scores:
        s.score = 3.4
    result = decide(body)
    assert result.verdict == "PIVOT" and result.what_would_make_go
    assert all(p.hypothetical for p in result.what_would_make_go)
    assert all(s.score == 3.4 for s in body.scores)
    body.gates.risk_assessed = False
    assert not decide(body).what_would_make_go
