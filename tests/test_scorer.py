from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from services.scorer.app import create_app
from shared.scoring import DimensionScore


def payload() -> dict[str, object]:
    return {
        "dimension": "demand_pain",
        "rubric_version": "demand_pain@v1",
        "idea": {"title": "Study helper", "text": "A plan for studying"},
        "evidence": [
            {
                "evidence_id": "demo_card#c0",
                "card_id": "demo_card",
                "quote": "Synthetic study text",
                "source": "synthetic-demo",
                "url": "https://example.com",
                "retrieved_at": datetime.now(UTC).isoformat(),
                "synthetic": True,
            }
        ],
    }


def test_mock_response_uses_only_supplied_ids_and_never_a_verdict() -> None:
    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == client.get("/ready").status_code == 200
        response = client.post("/score", json=payload())
        assert response.status_code == 200
        score = DimensionScore.model_validate(response.json())
        assert score.mock and score.score == 2.5 and score.evidence_ids == ["demo_card#c0"]
        assert "verdict" not in response.json()
        assert client.post("/score", json=payload()).json() == response.json()


def test_no_evidence_abstains_instead_of_inventing_ids() -> None:
    with TestClient(create_app()) as client:
        response = client.post("/score", json=payload() | {"evidence": []})
        assert response.json()["score"] is None
        assert response.json()["abstained"] and response.json()["evidence_ids"] == []


@pytest.mark.parametrize(
    "patch",
    [
        {"dimension": "verdict"},
        {"rubric_version": ""},
        {"evidence": [{"evidence_id": "fabricated"}]},
        {"unexpected": True},
    ],
)
def test_invalid_score_requests_are_safe(patch: dict[str, object]) -> None:
    with TestClient(create_app()) as client:
        response = client.post("/score", json=payload() | patch)
        assert (
            response.status_code == 422 and response.json()["error"]["code"] == "validation_error"
        )
