from typing import Protocol
from uuid import UUID

from redis.asyncio import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from shared.workflow import RunRecord


class RunStore(Protocol):
    async def save(self, run: RunRecord) -> None: ...
    async def load(self, run_id: UUID) -> RunRecord | None: ...
    async def ping(self) -> None: ...
    async def close(self) -> None: ...


class RedisRuns:
    def __init__(self, url: str, ttl: int = 3600) -> None:
        self.client = Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            retry=Retry(NoBackoff(), 0),
        )
        self.ttl = ttl

    async def save(self, run: RunRecord) -> None:
        await self.client.set(f"ig:run:{run.run_id}", run.model_dump_json(), ex=self.ttl)

    async def load(self, run_id: UUID) -> RunRecord | None:
        value = await self.client.get(f"ig:run:{run_id}")
        return RunRecord.model_validate_json(value) if value is not None else None

    async def ping(self) -> None:
        await self.client.ping()

    async def close(self) -> None:
        await self.client.aclose()
