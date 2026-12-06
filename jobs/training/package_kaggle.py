"""Stage only the preliminary dataset and rubric for a private Kaggle upload."""

from typing import Any

import hashlib
import json
import shutil
from pathlib import Path

from jobs.training.section10_verdict import verify

BASE = Path("data/local/finetune/corrected")


def package(base: Any = BASE) -> Any:
    verify()
    destination = base / "kaggle_upload"
    destination.mkdir(exist_ok=True)
    sources = {
        "train.jsonl": base / "preliminary" / "train.jsonl",
        "validation.jsonl": base / "preliminary" / "validation.jsonl",
        "ai_reviewed_heldout_proposals.jsonl": base / "ai_reviewed_heldout_proposals.jsonl",
        "rubrics-step5.json": Path("config/rubrics-step5.json"),
    }
    manifest = {}
    for name, source in sources.items():
        target = destination / name
        shutil.copyfile(source, target)
        manifest[name] = {
            "bytes": target.stat().st_size,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        }
    (destination / "UPLOAD_NOTES.txt").write_text(
        "Private Kaggle dataset for preliminary, unverified Step 6C training.\n"
        "No credentials, local databases, or private student profiles are included.\n"
        "Training and validation contain unverified Groq drafts.\n"
        "AI-reviewed held-out proposals are preliminary evaluation references only; never train on them.\n"
        "Public Hacker News quotations retain canonical IDs and source URLs.\n"
        "Qwen2.5-3B-Instruct is under the Qwen Research License (noncommercial use).\n",
        encoding="utf8",
    )
    (destination / "file_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf8"
    )
    return destination, manifest


if __name__ == "__main__":
    destination, manifest = package()
    print(destination, {name: details["bytes"] for name, details in manifest.items()})
