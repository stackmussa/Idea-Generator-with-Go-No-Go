"""Conservative, local checks for traceable Competition and Feasibility judgments.

These checks reject unsupported claims; they never choose a replacement score.
"""

from typing import Any

import json
import re
from pathlib import Path

RUBRIC_PATH = Path("config/rubrics-step5.json")
COMPETITION_CONDITIONS = {
    0: ("strong_direct_alternative",),
    1: ("several_strong_alternatives",),
    2: ("crowded_market", "room"),
    3: ("documented_alternative", "visible_limitation"),
    4: ("few_relevant_alternatives", "searched_scope"),
    5: ("strong_room_evidence", "bounded_segment"),
}
FEASIBILITY_CONDITIONS = {
    0: ("does_not_fit_resources",),
    1: ("major_resource_mismatch",),
    2: ("high_integration_or_scope_risk",),
    3: ("plausible_with_tradeoffs",),
    4: ("fits_resources_with_margin",),
    5: ("small_scope_with_margin",),
}
LIMITATION_TERMS = re.compile(
    r"\b(limit(?:ed|ation|ations)?|lack(?:s|ing)?|missing|only|cannot|can\'t|does not|doesn\'t|problem|issue|fails?|unsupported|incomplete|restricted|not yet|not fully)\b|\bnot\s+100%",
    re.I,
)
MISSING_LIMITATION = re.compile(
    r"\b(?:no|without)\s+(?:(?:documented|visible|explicit)\s+)?limitations?\b|\blimitations?\s+(?:are|were|is)?\s*(?:missing|unknown|undocumented)\b|\bdoes not (?:explicitly )?(?:state|show|document)\s+(?:the\s+)?(?:visible\s+)?limitations?\b",
    re.I,
)
OPTIONAL_TERMS = re.compile(
    r"\b(if you want|you can|optional|not required|may choose|could use|for production-grade|for a production-grade)\b",
    re.I,
)
HARDWARE_TERMS = re.compile(
    r"\b(home server|multiple (?:physical |virtual )?machines?|several machines?)\b", re.I
)
BLOCKER_TERMS = re.compile(
    r"\b(requires?|needs?|must|only|mismatch|conflicts?|block(?:er|s|ed)?|impossible)\b", re.I
)


def check_rubric_consistency(row: Any, judgment: Any, require_structured: Any = True) -> Any:
    """Raise ValueError on unsupported rubric conditions or optional-resource blockers."""
    data = judgment.model_dump() if hasattr(judgment, "model_dump") else judgment
    dimension = row["dimension"]
    if dimension not in ("competition", "feasibility") or data["score"] is None:
        return
    rubric = json.loads(RUBRIC_PATH.read_text(encoding="utf8"))
    if row["rubric_version"] != rubric["version"]:
        raise ValueError("rubric version mismatch")
    score = data["score"]
    if score not in range(6):
        raise ValueError("score outside rubric")
    reason = data["reason"]
    if dimension == "competition" and score == 3:
        if MISSING_LIMITATION.search(reason):
            raise ValueError("competition level 3 contradicts admitted missing limitation")
        quotes = [q["quote"] for q in data["supporting_quotes"]]
        if not any(LIMITATION_TERMS.search(quote) for quote in quotes):
            raise ValueError("competition level 3 has no quoted visible limitation")
    if dimension == "feasibility" and score in (0, 1):
        corpus = " ".join(e["quote"] for e in row["evidence"]).lower()
        has_laptop_option = "run everything on your laptop" in corpus or "vm on my laptop" in corpus
        hardware_claim = any(
            HARDWARE_TERMS.search(sentence)
            and BLOCKER_TERMS.search(sentence)
            and not OPTIONAL_TERMS.search(sentence)
            for sentence in re.split(r"(?<=[.!?])\s+", reason)
        )
        if (
            row["student_profile"]["compute"].lower() == "laptop"
            and has_laptop_option
            and hardware_claim
        ):
            raise ValueError("feasibility hard blocker conflicts with documented laptop option")
    if not require_structured:
        return
    required = (COMPETITION_CONDITIONS if dimension == "competition" else FEASIBILITY_CONDITIONS)[
        score
    ]
    facts = data.get("supporting_facts") or []
    conditions = data.get("rubric_conditions") or []
    by_id = {f["fact_id"]: f for f in facts}
    if not facts or len(by_id) != len(facts):
        raise ValueError("missing or duplicate supporting facts")
    evidence = {e["evidence_id"]: e["quote"] for e in row["evidence"]}
    cited = set(data["evidence_ids"])
    for fact in facts:
        if fact["evidence_id"] not in cited or fact["evidence_id"] not in evidence:
            raise ValueError("supporting fact has uncited evidence ID")
        if not fact["quote"] or fact["quote"] not in evidence[fact["evidence_id"]]:
            raise ValueError("supporting fact quotation is not exact")
    by_condition = {c["condition"]: c for c in conditions}
    if len(by_condition) != len(conditions):
        raise ValueError("duplicate rubric condition")
    for name in required:
        condition = by_condition.get(name)
        if not condition or not condition["supported"] or not condition["fact_ids"]:
            raise ValueError(f"unsupported rubric condition: {name}")
        if any(fact_id not in by_id for fact_id in condition["fact_ids"]):
            raise ValueError(f"rubric condition lacks a supplied fact: {name}")
    if dimension == "competition" and score == 3:
        linked = [by_id[fact_id] for fact_id in by_condition["visible_limitation"]["fact_ids"]]
        if not any(LIMITATION_TERMS.search(fact["quote"]) for fact in linked):
            raise ValueError("visible limitation condition lacks a limitation quotation")
    if dimension == "feasibility":
        profile = data.get("profile_check")
        student = row["student_profile"]
        if not profile or (
            profile.get("hours_total") != student["hours_per_week"] * student["weeks_available"]
            or profile.get("team_size") != student["team_size"]
            or profile.get("compute") != student["compute"]
        ):
            raise ValueError("feasibility profile check does not match supplied student")
        if score in (0, 1):
            blocker = [
                by_id[fact_id] for name in required for fact_id in by_condition[name]["fact_ids"]
            ]
            if not any(fact["requirement_status"] == "mandatory" for fact in blocker):
                raise ValueError("feasibility blocker has no mandatory requirement fact")
            if any(
                fact["requirement_status"] == "mandatory" and OPTIONAL_TERMS.search(fact["quote"])
                for fact in blocker
            ):
                raise ValueError("optional deployment configuration presented as mandatory")
