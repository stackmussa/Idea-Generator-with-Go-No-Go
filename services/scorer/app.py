import os

from fastapi import FastAPI

from services.scorer.service import mock_score
from shared.api import configure_api
from shared.scoring import DimensionScore, ScoreRequest


def create_app() -> FastAPI:
    if os.getenv("SCORER_MODE", "mock") == "base":
        from services.scorer.base import create_base_app

        return create_base_app()
    if os.getenv("SCORER_MODE", "mock") != "mock":
        raise ValueError("Only explicit mock scoring is implemented in Step 2")
    app = FastAPI(title="M10 Mock Scoring Interface", version="0.1.0")
    configure_api(app)

    @app.get("/health")
    @app.get("/ready")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "scorer", "mode": "mock"}

    @app.post("/score", response_model=DimensionScore)
    def score(body: ScoreRequest) -> DimensionScore:
        return mock_score(body)

    return app


app = create_app()
