"""Small cache boundary; production always uses Redis, tests can inject a store."""

from typing import Protocol

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry


class Store(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl: int) -> None: ...
    def delete(self, key: str) -> None: ...
    def ping(self) -> None: ...
    def allow(self, key: str, limit: int, period: int) -> bool: ...
    def close(self) -> None: ...


class RedisStore:
    def __init__(self, url: str) -> None:
        self.client = Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            retry=Retry(NoBackoff(), 0),
        )

    def get(self, key: str) -> str | None:
        result = self.client.get(key)
        return str(result) if result is not None else None

    def set(self, key: str, value: str, ttl: int) -> None:
        self.client.set(key, value, ex=ttl)

    def delete(self, key: str) -> None:
        self.client.delete(key)

    def ping(self) -> None:
        self.client.ping()

    def close(self) -> None:
        self.client.close()

    def allow(self, key: str, limit: int, period: int) -> bool:
        result = self.client.eval(
            "local n=redis.call('INCR',KEYS[1]); "
            "if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n",
            1,
            key,
            period,
        )
        return int(result) <= limit
