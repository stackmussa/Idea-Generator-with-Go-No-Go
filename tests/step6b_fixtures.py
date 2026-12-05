"""Synthetic Step 6B checkpoints for clean-checkout tests. No hosted output is copied."""

import hashlib
import json
from pathlib import Path

import pytest

from jobs.training import representative_batch, section10_verdict

DIMS = ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")
QUOTE = (
    "ExampleTool is an alternative on Android. ExampleTool has incomplete offline export. "
    "The prototype runs in a VM on my laptop. A home server is optional for production."
)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf8")


def judgment(row: dict, *, score: int | None = 2, reason: str | None = None) -> dict:
    evidence_id = row["evidence"][0]["evidence_id"] if row["evidence"] else None
    if score is None:
        return {
            "score": None,
            "confidence": 0,
            "evidence_ids": [],
            "reason": "The supplied evidence does not establish this dimension.",
            "abstained": True,
            "supporting_quotes": [],
            "evidence_relevant": False,
            "relevance_reason": "The supplied source has no relevant support for this idea.",
        }
    return {
        "score": score,
        "confidence": 0.5,
        "evidence_ids": [evidence_id],
        "reason": reason or "The supplied synthetic source supports this tentative score.",
        "abstained": False,
        "supporting_quotes": [{"evidence_id": evidence_id, "quote": QUOTE}],
        "evidence_relevant": True,
        "relevance_reason": "The supplied synthetic quotation concerns this idea.",
    }


def response(raw: dict) -> dict:
    return {
        "choices": [{"message": {"content": json.dumps(raw)}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 8},
    }


@pytest.fixture(autouse=True)
def synthetic_step6b(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request):
    base = tmp_path / "corrected"
    base.mkdir()
    rows = []
    for number in range(25):
        idea_id = f"synthetic_idea_{number:02d}"
        for dim in DIMS:
            eid = f"synthetic_card_{number:02d}#c0"
            evidence = [
                {
                    "evidence_id": eid,
                    "card_id": f"synthetic_card_{number:02d}",
                    "quote": QUOTE,
                    "source_url": "https://example.com/synthetic",
                    "source": "hackernews",
                    "retrieved_at": "2026-01-01T00:00:00Z",
                }
            ]
            rows.append(
                {
                    "example_id": f"{idea_id}:{dim}",
                    "idea_id": idea_id,
                    "idea_title": f"Synthetic idea {number:02d}",
                    "dimension": dim,
                    "rubric_version": "rubrics@step5.v1",
                    "evidence": evidence,
                    "evidence_ids": [eid],
                    "student_profile": {
                        "profile_id": f"synthetic_profile_{number:02d}",
                        "synthetic": True,
                        "skills": ["Python", "SQL", "Git", "Writing", "Research"],
                        "hours_per_week": 5,
                        "weeks_available": 12,
                        "team_size": 1,
                        "compute": "laptop",
                        "goal": "course_project",
                        "interests": ["research"],
                    },
                    "input": {
                        "idea": {
                            "title": f"Synthetic idea {number:02d}",
                            "text": "A synthetic example for local rubric tests.",
                        }
                    },
                }
            )
    # Four dimensions include one explicit insufficient-evidence candidate.
    for index, dim in enumerate(DIMS[:4]):
        row = next(
            x
            for x in rows
            if x["dimension"] == dim and x["idea_id"] == f"synthetic_idea_{index:02d}"
        )
        row["evidence"] = []
        row["evidence_ids"] = []
    # Mirror the production selector's first pass so four chosen ideas can be
    # placed in validation without changing its actual selection algorithm.
    ordered = sorted(
        rows,
        key=lambda row: hashlib.sha256(
            ("step6b-representative-18:" + row["example_id"]).encode()
        ).hexdigest(),
    )
    selected = []
    used = set()
    for dim in DIMS:
        pool = [row for row in ordered if row["dimension"] == dim and row["idea_id"] not in used]
        supported = [row for row in pool if row["evidence"]]
        insufficient = [row for row in pool if not row["evidence"]]
        choice = supported[: 2 if insufficient else 3]
        if insufficient:
            choice.append(insufficient[0])
        for row in choice:
            assert row["idea_id"] not in used
            used.add(row["idea_id"])
        selected.extend(choice)
    assert len(selected) == 18 and len(used) == 18
    validation = {row["idea_id"] for row in selected[:4]}
    all_ids = {row["idea_id"] for row in rows}
    section = []
    for i in range(12):
        section.append(
            {
                "idea_id": f"s10_synthetic_{i:02d}",
                "idea": {
                    "title": f"Section ten synthetic {i:02d}",
                    "text": f"An independent synthetic proposal {i:02d}.",
                },
                "student_profile": {
                    "synthetic": True,
                    "skills": ["Python", "SQL", "Git", "Writing", "Research"],
                    "hours_per_week": 5,
                    "weeks_available": 12,
                    "team_size": 1,
                    "compute": "laptop",
                    "goal": "course_project",
                    "interests": ["research"],
                },
                "review_status": "pending_human_approval",
                "human_verdict": None,
            }
        )
    manifest = {
        "training_ideas": sorted(all_ids - validation),
        "validation_ideas": sorted(validation),
        "heldout_ideas": [],
        "verdict_ideas_excluded": sorted(x["idea_id"] for x in section),
    }
    write_jsonl(base / "candidates.jsonl", rows)
    (base / "split_manifest.json").write_text(json.dumps(manifest), encoding="utf8")
    (base / "quality_sample.json").write_text(
        json.dumps(
            {
                "examples": [
                    {
                        "dimension": dim,
                        "example_id": next(
                            x["example_id"] for x in rows if x["dimension"] == dim and x["evidence"]
                        ),
                    }
                    for dim in DIMS
                ]
            }
        ),
        encoding="utf8",
    )
    proposal = tmp_path / "section10_verdict_ideas.json"
    proposal.write_text(json.dumps(section), encoding="utf8")

    # Historical fixture shapes are invented here. They test the replay rules
    # and contain no saved teacher text or private candidate.
    demand = next(x for x in rows if x["dimension"] == "demand_pain" and x["evidence"])
    old = judgment(demand)
    old.update(
        features={"pain_source": "synthetic"},
        gate_facts=["one", "two", "three"],
        supporting_quotes=[QUOTE],
    )
    write_jsonl(
        base / "pilot_responses.jsonl",
        [{"example_id": demand["example_id"], "response": response(old)}],
    )
    write_jsonl(
        base / "single_demand_json_object_response.jsonl",
        [{"example_id": demand["example_id"], "response": response(judgment(demand))}],
    )

    competition = next(x for x in rows if x["dimension"] == "competition" and x["evidence"])
    feasibility = next(x for x in rows if x["dimension"] == "feasibility" and x["evidence"])
    bad_comp = judgment(
        competition, score=3, reason="No limitations are documented for the synthetic alternative."
    )
    bad_comp["supporting_quotes"] = [
        {
            "evidence_id": competition["evidence_ids"][0],
            "quote": "ExampleTool is an alternative on Android.",
        }
    ]
    bad_feas = judgment(
        feasibility, score=1, reason="The project requires a home server for the student."
    )
    bad_feas["supporting_quotes"] = [
        {"evidence_id": feasibility["evidence_ids"][0], "quote": QUOTE},
        {
            "evidence_id": feasibility["evidence_ids"][0],
            "quote": "A home server is optional for production.",
        },
    ]
    comp_record = {
        "example_id": competition["example_id"],
        "dimension": "competition",
        "response": response(bad_comp),
    }
    feas_record = {
        "example_id": feasibility["example_id"],
        "dimension": "feasibility",
        "response": response(bad_feas),
    }
    write_jsonl(base / "remaining_pilot_responses.jsonl", [comp_record, feas_record])
    write_jsonl(base / "rubric_retest_responses.jsonl", [comp_record, feas_record])

    representative = []
    numerical = [
        row
        for row in selected
        if row["evidence"] and row["dimension"] not in ("competition", "feasibility")
    ][:7]
    evidence_abstain = [
        row
        for row in selected
        if row["evidence"] and row not in numerical and row["dimension"] != "competition"
    ][:2]
    for row in selected:
        if row in numerical:
            raw = judgment(row)
            raw.update(supporting_facts=[], rubric_conditions=[], profile_check={})
        elif not row["evidence"] or row in evidence_abstain:
            raw = judgment(row, score=None)
        elif row["dimension"] == "competition":
            raw = judgment(row, score=3)
            raw["supporting_facts"] = [
                {
                    "fact_id": "f1",
                    "evidence_id": row["evidence_ids"][0],
                    "quote": "ExampleTool is an alternative on Android.",
                    "statement": "A synthetic alternative is documented.",
                    "requirement_status": "context",
                }
            ]
            raw["rubric_conditions"] = [
                {"condition": "documented_alternative", "supported": True, "fact_ids": ["f1"]}
            ]
        else:
            raw = {}
        representative.append({"example_id": row["example_id"], "response": response(raw)})
    write_jsonl(base / "representative_18_responses.jsonl", representative)
    write_jsonl(
        base / "representative_18_quarantine.jsonl",
        [{"example_id": row["example_id"]} for row in numerical],
    )

    monkeypatch.setitem(request.module.__dict__, "BASE", base)
    monkeypatch.setattr(representative_batch, "BASE", base)
    monkeypatch.setattr(representative_batch, "PLAN", base / "representative_18_plan.json")
    monkeypatch.setattr(
        representative_batch, "verify", lambda: section10_verdict.verify(path=proposal, base=base)
    )
    monkeypatch.setitem(request.module.__dict__, "SECTION_PROPOSAL", proposal)
    return base
