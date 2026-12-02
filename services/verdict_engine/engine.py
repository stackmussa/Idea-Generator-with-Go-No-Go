"""M11: pure deterministic rules from Project.pdf §5. No model or HTTP calls."""

import hashlib
import json
import os
from pathlib import Path
from statistics import mean
from typing import Literal, cast

from shared.decision import (
    DIMENSIONS,
    Decision,
    DecisionInput,
    GateResult,
    Projection,
    SensitivityCase,
    VerdictLabel,
)
from shared.scoring import Dimension, DimensionScore

ROOT = Path(__file__).resolve().parents[2]


def load_config(path: Path | None = None) -> dict[str, object]:
    config = json.loads(
        (
            path or Path(os.getenv("VERDICT_CONFIG_PATH", str(ROOT / "config/verdict-v1.json")))
        ).read_text()
    )
    if config["dimension_order"] != list(DIMENSIONS):
        raise ValueError("Unsupported dimension order")
    if not 0 <= config["T_no"] < config["T_go"] <= 100:
        raise ValueError("Invalid decision thresholds")
    if not 0 <= config["floor"] <= 5 or not 0 <= config["confidence_floor"] <= 1:
        raise ValueError("Invalid floors")
    if any(
        len(values) != 6 or sum(values) != 100 or min(values) <= 0
        for values in config["weights"].values()
    ):
        raise ValueError("Invalid weights")
    return cast(dict[str, object], config)


def decide(body: DecisionInput, *, sensitivity: bool = True) -> Decision:
    body = DecisionInput.model_validate(body.model_dump())
    config = load_config()
    presets = cast(dict[str, list[float]], config["weights"])
    weights = dict(zip(DIMENSIONS, presets[body.profile.goal], strict=True))
    t_go, t_no = float(cast(float, config["T_go"])), float(cast(float, config["T_no"]))
    floor, conf_floor = (
        float(cast(float, config["floor"])),
        float(cast(float, config["confidence_floor"])),
    )
    originals = {s.dimension: s for s in body.scores}
    scores = {key: value.model_copy(deep=True) for key, value in originals.items()}
    evidence = {e.evidence_id: e for e in body.evidence.items if not e.synthetic}
    accepted = []
    seen: set[tuple[str, str]] = set()
    excerpts: list[tuple[str, str]] = []
    counts: dict[str, int] = {}
    for objection in sorted(body.objections, key=lambda o: (o.dimension, o.evidence_id, o.claim)):
        item = evidence.get(objection.evidence_id)
        identity = (objection.dimension, objection.claim.strip().casefold())
        # This minimal checker accepts only verbatim extractive negative claims,
        # never arbitrary model assertions merely carrying an existing ID.
        negative = any(
            term in objection.quote.casefold()
            for term in ("does not", "cannot", "missing", "no support", "not support", "unsafe")
        )
        if (
            item is None
            or len(objection.quote) < 20
            or objection.quote not in item.quote
            or objection.claim not in objection.quote
            or not negative
            or identity in seen
            or any(
                dimension == objection.dimension
                and (quote in objection.quote.casefold() or objection.quote.casefold() in quote)
                for dimension, quote in excerpts
            )
            or counts.get(objection.dimension, 0) >= 2
        ):
            continue
        seen.add(identity)
        excerpts.append((objection.dimension, objection.quote.casefold()))
        score = scores[objection.dimension]
        if score.score is not None:
            score.score = max(0, score.score - 0.5)
            score.confidence = max(0, score.confidence - 0.1)
            counts[objection.dimension] = counts.get(objection.dimension, 0) + 1
            accepted.append(objection)

    gates = body.gates
    available = body.profile.hours_per_week * body.profile.weeks_available * body.profile.team_size
    # Profile hours are per person. Effort is total team person-hours, multiplied once.
    outcomes = [
        GateResult(
            name="evidence",
            status="pass"
            if gates.independent_sources >= 3 and len(gates.platforms) >= 2
            else "fail",
            reason=f"{gates.independent_sources} independent documents across {len(gates.platforms)} platforms; require 3 and 2.",
        ),
        GateResult(
            name="feasibility",
            status="unknown"
            if gates.estimated_hours is None
            else "pass"
            if gates.estimated_hours <= available
            else "fail",
            reason="Effort not assessed."
            if gates.estimated_hours is None
            else f"Estimated {gates.estimated_hours:g} team person-hours; {available:g} available; gap {max(0, gates.estimated_hours - available):g}. Basis: {gates.effort_basis}",
        ),
        GateResult(
            name="risk",
            status="unknown"
            if not gates.risk_assessed
            else "fail"
            if gates.risk_blocker
            else "pass",
            reason=gates.risk_blocker
            or (
                "No supported blocker within the assessed scope."
                if gates.risk_assessed
                else "Risk remains unassessed."
            ),
        ),
        GateResult(
            name="duplicate",
            status="unknown"
            if not gates.duplicate_assessed
            else "fail"
            if gates.duplicate_product
            and (scores["differentiation"].score is None or scores["differentiation"].score < 3)
            else "pass",
            reason=f"Same-user/core-feature product: {gates.duplicate_product}; differentiation must be >=3."
            if gates.duplicate_product
            else "No supported exact clone in the assessed retrieval scope."
            if gates.duplicate_assessed
            else "Duplicate scope remains unassessed.",
        ),
    ]
    primary: VerdictLabel | None = None
    reason = ""
    for index, gate in enumerate(outcomes):
        if gate.status != "pass":
            primary = (
                "INSUFFICIENT_EVIDENCE"
                if gate.name == "evidence" or gate.status == "unknown"
                else "NO-GO"
            )
            reason = gate.reason
            outcomes = outcomes[: index + 1] + [
                g.model_copy(update={"status": "not_assessed"}) for g in outcomes[index + 1 :]
            ]
            break
    confidence = 0.7 * mean(s.confidence for s in scores.values()) + 0.3 * min(
        1, gates.independent_sources / 5
    )
    weakest = min(
        DIMENSIONS,
        key=lambda d: (scores[d].score if scores[d].score is not None else -1, DIMENSIONS.index(d)),
    )

    def weighted(
        values: dict[Dimension, DimensionScore], ws: dict[Dimension, float]
    ) -> tuple[VerdictLabel, float | None]:
        if (
            any(s.abstained or s.mock or s.score is None for s in values.values())
            or confidence < conf_floor
        ):
            return "INSUFFICIENT_EVIDENCE", None
        total = sum(ws[d] * cast(float, values[d].score) for d in DIMENSIONS) / 5
        if total >= t_go and all(cast(float, values[d].score) >= floor for d in DIMENSIONS[:5]):
            return "GO", total
        return ("PIVOT" if total >= t_no else "NO-GO"), total

    score_value = None
    scenarios: list[SensitivityCase] = []
    projections: list[Projection] = []
    if primary is None:
        primary, score_value = weighted(scores, weights)
        reason = (
            "At least one dimension abstained, was mocked, or overall confidence is below its threshold."
            if primary == "INSUFFICIENT_EVIDENCE"
            else f"Weighted rules yield {primary}; weakest dimension: {weakest}."
        )
        if sensitivity and score_value is not None:
            for dimension in DIMENSIONS:
                for scale in (0.8, 1.2):
                    changed = weights[dimension] * scale
                    remaining_scale = (100 - changed) / (100 - weights[dimension])
                    ws = {
                        d: changed if d == dimension else w * remaining_scale
                        for d, w in weights.items()
                    }
                    label, total = weighted(scores, ws)
                    scenarios.append(
                        SensitivityCase(
                            change=f"{dimension} weight x{scale:g}; others redistributed proportionally",
                            verdict=label,
                            score=total,
                        )
                    )
            least = min(DIMENSIONS, key=lambda d: (scores[d].confidence, DIMENSIONS.index(d)))
            for delta in (-1, 1):
                values = {d: s.model_copy(deep=True) for d, s in scores.items()}
                values[least].score = min(5, max(0, cast(float, values[least].score) + delta))
                # Duplicate exception is rerun if differentiation is perturbed.
                label, total = weighted(values, weights)
                if gates.duplicate_product and cast(float, values["differentiation"].score) < 3:
                    label, total = "NO-GO", None
                scenarios.append(
                    SensitivityCase(
                        change=f"Least-confident {least} score {delta:+d}",
                        verdict=label,
                        score=total,
                    )
                )
            if primary != "GO":
                for dimension in DIMENSIONS:
                    start = cast(float, scores[dimension].score)
                    for tick in range(1, 51):
                        value = min(5, start + tick / 10)
                        changed_scores = {d: s.model_copy(deep=True) for d, s in scores.items()}
                        changed_scores[dimension].score = value
                        label, total = weighted(changed_scores, weights)
                        if label == "GO" and total is not None:
                            projections.append(
                                Projection(
                                    dimension=dimension,
                                    from_score=start,
                                    to_score=value,
                                    projected_score=total,
                                    change={
                                        "demand_pain": "Narrow the first user group and collect direct reports of a recurring unmet problem",
                                        "competition": "Focus on a segment underserved by the cited alternatives and verify competing products",
                                        "differentiation": "Specify and verify one useful capability missing from the cited alternatives",
                                        "feasibility": "Remove an integration or platform from the first release and validate the revised effort estimate",
                                        "risk": "Remove sensitive data or a restricted dependency and verify the remaining evidence-backed risks",
                                        "learning": "Choose a demonstrable learning outcome aligned with the student's profile",
                                    }[dimension]
                                    + f"; this assumes a rescored value of {value:g}. Actual scope changes rerun the scorers.",
                                )
                            )
                            break
                        if value == 5:
                            break
                projections.sort(
                    key=lambda p: (p.to_score - p.from_score, DIMENSIONS.index(p.dimension))
                )
    stability: Literal["NOT_ASSESSED", "BORDERLINE", "STABLE"] = (
        "NOT_ASSESSED"
        if not scenarios
        else "BORDERLINE"
        if any(s.verdict != primary for s in scenarios)
        else "STABLE"
    )
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    return Decision(
        verdict=primary,
        score=score_value,
        confidence=confidence,
        stability=stability,
        gates=outcomes,
        scores=[scores[d] for d in DIMENSIONS],
        original_scores=[originals[d] for d in DIMENSIONS],
        adjustments=accepted,
        weights={str(k): v for k, v in weights.items()},
        thresholds={"T_go": t_go, "T_no": t_no, "floor": floor, "confidence_floor": conf_floor},
        weakest_dimension=weakest,
        reason=reason,
        sensitivity=scenarios,
        what_would_make_go=projections[:3],
        versions={
            "engine": "m11@v1",
            "configuration": str(config["version"]),
            "configuration_sha256": digest,
            "profile": str(body.profile.profile_version),
            "evidence": body.evidence.corpus_revision,
        },
    )
