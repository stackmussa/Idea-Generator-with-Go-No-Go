"""Deterministic test doubles; never used as production dependency fallbacks."""

from alembic import command
from alembic.config import Config
from redis.exceptions import ConnectionError
from sqlalchemy import Engine


def migrate(engine: Engine) -> None:
    config = Config("services/profile/alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


class MemoryStore:
    def __init__(self) -> None:
        self.data: dict[str, tuple[str, float]] = {}
        self.now = 0.0
        self.unavailable = False

    def ping(self) -> None:
        if self.unavailable:
            raise ConnectionError("private redis connection information")

    def get(self, key: str) -> str | None:
        self.ping()
        value = self.data.get(key)
        return value[0] if value and value[1] > self.now else None

    def set(self, key: str, value: str, ttl: int) -> None:
        self.ping()
        self.data[key] = (value, self.now + ttl)

    def delete(self, key: str) -> None:
        self.ping()
        self.data.pop(key, None)

    def allow(self, key: str, limit: int, period: int) -> bool:
        value = int(self.get(key) or 0)
        if value == 0:
            self.set(key, "1", period)
        else:
            self.data[key] = (str(value + 1), self.data[key][1])
        return value + 1 <= limit

    def close(self) -> None:
        pass
