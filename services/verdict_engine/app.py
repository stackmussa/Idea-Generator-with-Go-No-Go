import os
from pathlib import Path

from fastapi import FastAPI

from services.verdict_engine.engine import decide, load_config
from shared.api import configure_api
from shared.decision import Decision, DecisionInput

app = FastAPI(title="M11 Deterministic Verdict Engine", version="1.0.0")
configure_api(app)


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    load_config(
        Path(os.environ["VERDICT_CONFIG_PATH"]) if os.getenv("VERDICT_CONFIG_PATH") else None
    )
    return {"status": "ready", "service": "verdict-engine", "version": "m11@v1"}


@app.post("/verdict", response_model=Decision)
@app.post("/whatif", response_model=Decision)
def verdict(body: DecisionInput) -> Decision:
    return decide(body)
