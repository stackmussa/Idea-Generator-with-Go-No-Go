"""Prepare and verify the independent, human-labelled Section 10 verdict set."""

from typing import Any

import argparse
import hashlib
import json
import re
from pathlib import Path

from shared.contracts import StudentProfileInput

BASE = Path("data/local/finetune/corrected")
OUTPUT = Path("data/local/finetune/section10_verdict_ideas.json")

# Sampling strata are coverage targets, not verdicts. Both reviewers must label independently.

PROFILES = (
    {
        "skills": ["Python", "SQL", "Git", "Writing", "Research"],
        "hours_per_week": 8,
        "weeks_available": 12,
        "team_size": 1,
        "compute": "laptop",
        "goal": "course_project",
        "interests": ["civic technology"],
    },
    {
        "skills": ["JavaScript", "React", "Git", "UX design", "HTML"],
        "hours_per_week": 6,
        "weeks_available": 10,
        "team_size": 1,
        "compute": "laptop",
        "goal": "portfolio",
        "interests": ["accessibility"],
    },
    {
        "skills": ["Python", "Linux", "Security", "Git", "Documentation"],
        "hours_per_week": 5,
        "weeks_available": 12,
        "team_size": 1,
        "compute": "laptop",
        "goal": "course_project",
        "interests": ["privacy"],
    },
)


def normalized(value: Any) -> Any:
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def proposals() -> Any:
    IDEAS = json.loads(OUTPUT.with_name("section10_prompts.json").read_text(encoding="utf8"))
    result = []
    for index, (title, description, stratum) in enumerate(IDEAS, 1):
        profile = {
            "profile_id": f"section10_synthetic_{index:02d}",
            "synthetic": True,
            **PROFILES[(index - 1) % len(PROFILES)],
        }
        StudentProfileInput.model_validate({k: profile[k] for k in PROFILES[0]})
        result.append(
            {
                "idea_id": "s10_" + hashlib.sha256(normalized(title).encode()).hexdigest()[:16],
                "idea": {"title": title, "text": description},
                "student_profile": profile,
                "sampling_stratum": stratum,
                "human_verdict": None,
                "review_status": "pending_human_approval",
                "reviewers": [],
                "source": "Project_Guide.pdf Section 10 proposal; not a human label",
            }
        )
    return result


def verify(path: Any = OUTPUT, base: Any = BASE) -> Any:
    entries = json.loads(path.read_text(encoding="utf8"))
    rows = [
        json.loads(line)
        for line in (base / "candidates.jsonl").read_text(encoding="utf8").splitlines()
        if line
    ]
    manifest = json.loads((base / "split_manifest.json").read_text(encoding="utf8"))
    train_ids = {r["idea_id"] for r in rows}
    split_ids = set().union(
        *(set(manifest[name]) for name in ("training_ideas", "validation_ideas", "heldout_ideas"))
    )
    verdict_ids = {r["idea_id"] for r in entries}
    verdict_titles = {normalized(r["idea"]["title"]) for r in entries}
    training_titles = {normalized(r["idea_title"]) for r in rows}
    verdict_descriptions = {normalized(r["idea"]["text"]) for r in entries}
    training_descriptions = {normalized(r["input"]["idea"]["text"]) for r in rows}
    if len(entries) != len(verdict_ids) or len(entries) != len(verdict_titles):
        raise ValueError("Duplicate Section 10 idea or title")
    if (
        verdict_ids & train_ids
        or verdict_ids & split_ids
        or verdict_titles & training_titles
        or verdict_descriptions & training_descriptions
    ):
        raise ValueError("Section 10 idea overlaps scoring-model candidate or split")
    if (
        manifest.get("verdict_ideas_excluded")
        and set(manifest["verdict_ideas_excluded"]) != verdict_ids
    ):
        raise ValueError("Section 10 exclusion manifest does not match proposed ideas")
    for entry in entries:
        if (
            entry["review_status"] == "pending_human_approval"
            and entry["human_verdict"] is not None
        ):
            raise ValueError("Unapproved proposal contains a verdict")
        profile = entry["student_profile"]
        if profile["synthetic"] is not True:
            raise ValueError("Non-synthetic profile in proposal")
        StudentProfileInput.model_validate({k: profile[k] for k in PROFILES[0]})
    return {
        "verdict_ideas": len(entries),
        "candidate_ideas": len(train_ids),
        "split_ideas": len(split_ids),
        "id_overlap": 0,
        "title_overlap": 0,
        "human_approval": "pending"
        if any(r["review_status"] == "pending_human_approval" for r in entries)
        else "recorded",
        "human_verdicts": sum(r["human_verdict"] is not None for r in entries),
    }


def main() -> Any:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--register", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        if OUTPUT.exists():
            raise SystemExit("Section 10 proposal already exists; refusing to overwrite reviews")
        OUTPUT.write_text(
            json.dumps(proposals(), ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    result = verify()
    if args.register:
        manifest_path = BASE / "split_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf8"))
        entries = json.loads(OUTPUT.read_text(encoding="utf8"))
        manifest["verdict_ideas_excluded"] = sorted(r["idea_id"] for r in entries)
        manifest["verdict_exclusion_source"] = str(OUTPUT)
        manifest["verdict_idea_approval"] = "pending_human_approval"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
