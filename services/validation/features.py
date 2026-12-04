"""Computed features and explicit engineering estimates; no LLM arithmetic."""

import re

from shared.contracts import IdeaInput, StudentProfileResponse
from shared.decision import EvidenceSnapshot, GateInputs
from shared.grounding import independent_cards
from shared.scoring import DimensionScore

EFFORT = {
    "web": 24,
    "dashboard": 16,
    "offline": 24,
    "mobile": 48,
    "api": 32,
    "login": 24,
    "database": 20,
    "payment": 48,
    "machine learning": 80,
    "llm": 80,
    "realtime": 40,
    "collaboration": 32,
}


def features(
    idea: IdeaInput, profile: StudentProfileResponse, snapshot: EvidenceSnapshot
) -> dict[str, float]:
    docs = independent_cards(snapshot.cards)
    text = (idea.title + " " + idea.text).casefold()
    tasks = {key: hours for key, hours in EFFORT.items() if key in text}
    # Planning estimate, not an empirical measured effort or a model-produced fact.
    estimate = 32 + sum(tasks.values())
    skills = {word.casefold() for skill in profile.skills for word in re.findall(r"\w+", skill)}
    words = set(re.findall(r"\w+", text))
    return {
        "independent_sources": float(len(docs)),
        "platforms": float(len({c.source for c in docs})),
        "estimated_team_person_hours": float(estimate),
        "available_team_person_hours": profile.hours_per_week
        * profile.weeks_available
        * profile.team_size,
        "skill_term_overlap": float(len(words & skills)),
        "profile_version": float(profile.profile_version),
        "effort_components": float(len(tasks)),
        "evidence_items": float(len(snapshot.items)),
        "trend_assessed": 0.0,
    }


def gates(
    idea: IdeaInput,
    snapshot: EvidenceSnapshot,
    values: dict[str, float],
    scores: list[DimensionScore],
) -> GateInputs:
    docs = independent_cards(snapshot.cards)
    by_dimension = {score.dimension: score for score in scores}
    text = (idea.title + " " + idea.text).casefold()
    sensitive = any(
        term in text
        for term in (
            "diagnos",
            "medical advice",
            "surveillance",
            "biometric",
            "loan approval",
            "weapon",
            "personal data",
            "password collection",
        )
    )
    risk = by_dimension["risk"]
    competition = by_dimension["competition"]
    blockers = [
        fact.value
        for fact in risk.gate_facts
        if fact.kind == "risk_blocker"
        and any(
            term in fact.quote.casefold()
            for term in ("unsafe", "illegal", "prohibited", "license restrict")
        )
    ]
    clone_names = []
    idea_words = {word for word in re.findall(r"\w+", text) if len(word) > 3}
    cards = {card.id: card for card in snapshot.cards}
    for fact in competition.gate_facts:
        card = cards.get(fact.evidence_id.split("#")[0])
        if (
            fact.kind == "duplicate_product"
            and card
            and fact.value.casefold() == card.name.casefold()
        ):
            card_words = set(re.findall(r"\w+", card.text.casefold()))
            if idea_words and len(idea_words & card_words) / len(idea_words) >= 0.85:
                clone_names.append(fact.value)
    # Operational scope is explicitly limited to retrieved public evidence. Unknown
    # model assessments and sensitive use cases cannot become a known passing gate.
    risk_known = bool(blockers) or (
        not sensitive and not risk.abstained and risk.confidence >= 0.6 and bool(risk.evidence_ids)
    )
    duplicate_known = bool(clone_names) or (
        not competition.abstained
        and competition.confidence >= 0.6
        and bool(competition.evidence_ids)
    )
    return GateInputs(
        independent_sources=len(docs),
        platforms=sorted({c.source for c in docs}),
        source_ids=[c.id for c in docs],
        estimated_hours=values["estimated_team_person_hours"],
        effort_basis="engineering-estimate@v1: 32h prototype base plus explicit component allowances "
        + ", ".join(f"{key}={hours}h" for key, hours in EFFORT.items() if key in text),
        risk_blocker=blockers[0] if blockers else None,
        risk_assessed=risk_known,
        duplicate_product=clone_names[0] if clone_names else None,
        duplicate_assessed=duplicate_known,
        evidence_ids=sorted({e for score in scores for e in score.evidence_ids}),
        policy_version="retrieved-scope-gates@v1",
    )
