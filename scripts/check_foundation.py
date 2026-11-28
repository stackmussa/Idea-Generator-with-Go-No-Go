"""Validate configuration syntax and starting rubric invariants."""
import json
from pathlib import Path
import yaml

root = Path(__file__).resolve().parents[1]
files = [root / "docker-compose.yml", *root.glob("k8s/**/*.yaml"), *root.glob(".github/workflows/*.yml")]
for path in files:
    documents = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
    if not documents or any(not isinstance(doc, dict) for doc in documents):
        raise ValueError(f"Invalid configuration document: {path}")
config = json.loads((root / "config/verdict-v1.json").read_text())
assert len(config["dimension_order"]) == 6
assert all(len(w) == 6 and sum(w) == 100 for w in config["weights"].values())
assert 0 <= config["T_no"] < config["T_go"] <= 100
assert 0 <= config["floor"] <= 5
print(f"Validated {len(files)} YAML files and verdict preset invariants")
