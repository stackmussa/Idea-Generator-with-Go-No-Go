from shared.scoring import DimensionScore, ScoreRequest


def mock_score(request: ScoreRequest) -> DimensionScore:
    abstain = not request.evidence
    return DimensionScore(
        dimension=request.dimension,
        score=None if abstain else 2.5,
        confidence=0.0 if abstain else 0.1,
        evidence_ids=[item.evidence_id for item in request.evidence[:3]],
        features={"n_supplied_evidence": float(len(request.evidence))},
        reason="No evidence supplied; abstaining."
        if abstain
        else "Fixed mock score for Step 2 integration; not a model assessment or market judgment.",
        rubric_version=request.rubric_version,
        model="mock-step2@v1",
        mock=True,
        abstained=abstain,
    )
