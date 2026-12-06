"""Deterministic idea-level 40/10 split; verdict evaluation ideas are excluded."""

from typing import Any

import argparse
import json
import hashlib
from pathlib import Path


def main() -> Any:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=Path("data/local/finetune/candidates.jsonl"))
    p.add_argument("--out", type=Path, default=Path("data/local/finetune"))
    p.add_argument("--verdict-ideas", type=Path, default=None)
    a = p.parse_args()
    rows = [json.loads(x) for x in a.input.read_text(encoding="utf8").splitlines() if x]
    excluded = (
        set(json.loads(a.verdict_ideas.read_text(encoding="utf8"))) if a.verdict_ideas else set()
    )
    included = {r["idea_id"] for r in rows}
    if included & excluded:
        raise SystemExit(
            "Section 10 verdict idea overlaps candidate catalog; revise catalog before splitting"
        )
    ideas = sorted(included, key=lambda x: hashlib.sha256(("step6a-v1:" + x).encode()).hexdigest())
    if len(ideas) != 50:
        raise SystemExit(f"Expected 50 eligible ideas; found {len(ideas)}")
    test = set(ideas[:10])
    train = set(ideas[10:])
    val = set(
        sorted(train, key=lambda x: hashlib.sha256(("validation:" + x).encode()).hexdigest())[:8]
    )
    for name, ids in [("heldout", test), ("train", train - val), ("validation", val)]:
        (a.out / f"{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows if r["idea_id"] in ids),
            encoding="utf8",
        )
    (a.out / "split_manifest.json").write_text(
        json.dumps(
            {
                "seed": "step6a-v1",
                "training_ideas": sorted(train - val),
                "validation_ideas": sorted(val),
                "heldout_ideas": sorted(test),
                "verdict_ideas_excluded": sorted(excluded),
                "verdict_exclusion_source": str(a.verdict_ideas)
                if a.verdict_ideas
                else "no Section 10 idea list supplied",
            },
            indent=2,
        ),
        encoding="utf8",
    )
    print(f"ideas train={len(train - val)} validation={len(val)} heldout={len(test)}")


if __name__ == "__main__":
    main()
