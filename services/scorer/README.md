# M10 mock scoring interface

Nisar Step 2 / IG-12. FastAPI POST /score uses shared/scoring.py and canonical
IdeaInput/EvidenceItem. /health and /ready explicitly report mock mode. Only
SCORER_MODE=mock is supported; no weights, hosted API, training or fallback.

The response is deterministic: 2.5 with confidence 0.1 when evidence is supplied,
and only supplied evidence IDs are cited. Empty evidence returns an abstention
(score null, confidence 0, no IDs). mock=true/model=mock-step2@v1 and the reason
make it explicit this is an integration fixture, not a real rubric assessment.
It never returns a verdict. M11 remains the future deterministic verdict owner.

Run python -m uvicorn services.scorer.app:app --port 8010; tests:
python -m pytest tests/test_scorer.py -q. Build the module Dockerfile from root.
Fine-tuning/real model serving remains later work in jobs/finetune/README.md.
