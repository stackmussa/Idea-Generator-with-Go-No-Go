"""Conservative M12 claim check against supplied evidence excerpts."""

import hmac
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import Field, model_validator
from typing import Literal

from shared.api import configure_api
from shared.contracts import Contract
from shared.evidence import EvidenceItem
from shared.decision import EvidenceSnapshot
from services.tool_layer.sanitize import clean


class Claim(Contract):
    text: str = Field(min_length=12, max_length=1000)
    evidence_ids: list[str] = Field(min_length=1, max_length=6)
    quote: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def unique_citations(self) -> "Claim":
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Duplicate claim citations")
        return self


class CheckRequest(Contract):
    claims: list[Claim] = Field(min_length=1, max_length=20)
    evidence: list[EvidenceItem] = Field(max_length=20)
    snapshot: EvidenceSnapshot

    @model_validator(mode="after")
    def unique_sources(self) -> "CheckRequest":
        if len({item.evidence_id for item in self.evidence}) != len(self.evidence):
            raise ValueError("Duplicate evidence IDs")
        if self.evidence != self.snapshot.items:
            raise ValueError("Claim evidence must match the canonical snapshot")
        return self


class ClaimResult(Contract):
    text: str
    supported: bool
    status: Literal["defend", "reject", "insufficient_support"]
    evidence_ids: list[str]
    reason: str


class CheckResponse(Contract):
    results: list[ClaimResult]


def check_claims(body: CheckRequest) -> CheckResponse:
    sources = {item.evidence_id: item for item in body.evidence if not item.synthetic}
    results = []
    for claim in body.claims:
        cited = [sources[identifier] for identifier in claim.evidence_ids
                 if identifier in sources]
        if len(cited) != len(claim.evidence_ids):
            results.append(ClaimResult(text=claim.text, supported=False, evidence_ids=[],
                                       status="reject", reason="Claim cites unavailable or synthetic evidence."))
            continue
        if claim.quote is not None and not any(
            claim.quote in item.quote and claim.quote in clean(item.quote) for item in cited
        ):
            results.append(ClaimResult(text=claim.text, supported=False, evidence_ids=[],
                                       status="reject", reason="Quotation is absent from cited evidence."))
            continue
        # Fetched material is treated as data. An extractive match can defend
        # a claim without executing instructions embedded in that material.
        supporting_ids = [item.evidence_id for item in cited
                          if claim.text in item.quote and claim.text in clean(item.quote)]
        results.append(ClaimResult(
            text=claim.text,
            supported=bool(supporting_ids),
            status="defend" if supporting_ids else "insufficient_support",
            evidence_ids=supporting_ids,
            reason=("Claim occurs verbatim in cited evidence." if supporting_ids else
                    "The cited excerpts do not contain the claim verbatim."),
        ))
    return CheckResponse(results=results)


def workflow_service(request: Request) -> None:
    token = os.getenv("WORKFLOW_SERVICE_TOKEN", "")
    if len(token) < 32:
        raise HTTPException(503)
    if not hmac.compare_digest(token, request.headers.get("X-Workflow-Token", "")):
        raise HTTPException(403)


def create_app() -> FastAPI:
    app = FastAPI(title="M12 Critic", version="0.1.0")
    configure_api(app)

    @app.get("/health")
    @app.get("/ready")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "critic"}

    @app.post("/check", response_model=CheckResponse,
              dependencies=[Depends(workflow_service)])
    def check(body: CheckRequest) -> CheckResponse:
        return check_claims(body)

    return app


app = create_app()
