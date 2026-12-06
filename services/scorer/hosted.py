"""Internal-only M10 client for M5 hosted completion."""
import os
import httpx
from shared.hosted_scoring import HostedCompletionRequest, HostedCompletionResponse


class HostedScorerFallback:
    def __init__(self, *, enabled: bool | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.enabled = (os.getenv('HOSTED_FALLBACK_ENABLED', 'false').lower() == 'true'
                        if enabled is None else enabled)
        self.token = os.getenv('WORKFLOW_SERVICE_TOKEN', '')
        self.origin = os.getenv('HOSTED_FALLBACK_M5_URL', 'http://tool-live:8000')
        if self.origin != 'http://tool-live:8000':
            raise ValueError('Hosted fallback must route through the private M5 service')
        self.transport = transport

    async def complete(self, system: str, payload: dict[str, object]) -> HostedCompletionResponse:
        if not self.enabled or len(self.token) < 32:
            raise ValueError('hosted_fallback_unavailable')
        async with httpx.AsyncClient(timeout=95, follow_redirects=False,
                                     trust_env=False, transport=self.transport) as client:
            response = await client.post(self.origin + '/model-completion',
                headers={'X-Workflow-Token': self.token},
                json=HostedCompletionRequest(system=system, payload=payload).model_dump(mode='json'))
            response.raise_for_status()
            return HostedCompletionResponse.model_validate(response.json())
