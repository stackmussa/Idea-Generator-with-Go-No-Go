"""Internal M10 to M5 hosted completion contract."""
from typing import Annotated, Any

from pydantic import Field
from shared.contracts import Contract


class HostedCompletionRequest(Contract):
    system: Annotated[str, Field(min_length=20, max_length=5000)]
    payload: dict[str, Any]


class HostedCompletionResponse(Contract):
    raw: str
    model: str
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    latency_ms: int
