"""Bounded local Ollama adapter for the exact Qwen2.5 1.5B Q8_0 tag."""

import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx

from services.scorer.provider import (
    MODEL,
    Q8_OFFICIAL_DIGEST_PREFIX,
    Q8_TAG,
    ModelUnavailable,
    free_memory_bytes,
)

TAG = Q8_TAG


@dataclass(frozen=True)
class OllamaSettings:
    endpoint: str = "http://127.0.0.1:11434"
    tag: str = TAG
    context: int = 2048
    output: int = 256
    deadline: float = 220
    temperature: float = 0.0
    keep_alive: str = "5m"

    def __post_init__(self) -> None:
        origin = httpx.URL(self.endpoint)
        if (
            origin.scheme != "http"
            or origin.host not in {"127.0.0.1", "localhost", "host.docker.internal"}
            or origin.port != 11434
            or origin.userinfo
            or origin.query
            or origin.fragment
            or origin.path not in {"", "/"}
        ):
            raise ValueError("Ollama must use the local Windows host on port 11434")
        if self.tag != TAG:
            raise ValueError("Only the exact Qwen2.5-1.5B-Instruct Q8_0 tag is allowed")
        if not 256 <= self.context <= 2048 or not 64 <= self.output <= 256:
            raise ValueError("Ollama context/output exceed the local profile")
        if not 1 <= self.deadline <= 300 or not 0 <= self.temperature <= 0.3:
            raise ValueError("Invalid local inference budget")
        if self.keep_alive not in {"0", "1m", "5m", "10m"}:
            raise ValueError("Invalid bounded model residency")

    @classmethod
    def from_env(cls) -> "OllamaSettings":
        return cls(
            endpoint=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"),
            tag=os.getenv("OLLAMA_MODEL_TAG", TAG),
            context=int(os.getenv("MODEL_CONTEXT_LENGTH", "2048")),
            output=int(os.getenv("MODEL_MAX_NEW_TOKENS", "256")),
            deadline=float(os.getenv("MODEL_TIMEOUT_SECONDS", "220")),
            temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0")),
            keep_alive=os.getenv("OLLAMA_KEEP_ALIVE", "5m"),
        )


class OllamaQwen:
    def __init__(
        self, settings: OllamaSettings, transport: httpx.BaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.client = httpx.Client(
            base_url=settings.endpoint,
            timeout=httpx.Timeout(settings.deadline, connect=3, write=3, pool=3),
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        )
        self.lock = threading.Lock()
        # Two admitted workflows may each fan out to six dimensions. Only one
        # request runs against Ollama; the rest wait within a finite queue.
        self.slots = threading.BoundedSemaphore(12)
        self.model: object | None = None
        self.last_metrics: dict[str, int] = {}
        self.metadata: dict[str, object] = {
            "model": MODEL,
            "tag": TAG,
            "provider": "ollama",
            "dtype": "int8",
            "quantization": "Q8_0",
            "loaded": False,
            "fine_tuned": False,
            "context": settings.context,
        }

    def close(self) -> None:
        self.client.close()

    def _json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self.client.request(method, path, **kwargs)
            response.raise_for_status()
            value = response.json()
            if not isinstance(value, dict):
                raise ModelUnavailable("Ollama returned a non-object response")
            return value
        except (httpx.HTTPError, ValueError, RuntimeError) as error:
            raise ModelUnavailable("Local Ollama is unavailable or returned invalid JSON") from error

    def is_ready(self) -> bool:
        if self.model is None:
            return False
        try:
            tags = self._json("GET", "/api/tags").get("models")
        except ModelUnavailable:
            return False
        return isinstance(tags, list) and any(
            isinstance(entry, dict)
            and entry.get("name") == TAG
            and entry.get("digest") == self.metadata.get("digest")
            for entry in tags
        )

    def load(self) -> None:
        if self.model is not None:
            return
        shown = self._json("POST", "/api/show", json={"model": TAG})
        details = shown.get("details")
        if not isinstance(details, dict) or any(
            details.get(key) != expected
            for key, expected in (
                ("format", "gguf"),
                ("family", "qwen2"),
                ("quantization_level", "Q8_0"),
            )
        ):
            raise ModelUnavailable("Installed Ollama model is not Qwen2.5 1.5B Q8_0")
        if details.get("parameter_size") not in {"1.5B", "1.54B"}:
            raise ModelUnavailable("Installed Ollama model has the wrong parameter count")
        info = shown.get("model_info")
        if isinstance(info, dict):
            count = info.get("general.parameter_count")
            if count is not None and (
                not isinstance(count, int) or not 1_500_000_000 <= count <= 1_600_000_000
            ):
                raise ModelUnavailable("Installed Ollama model has the wrong architecture size")
        tags = self._json("GET", "/api/tags").get("models")
        match = next(
            (entry for entry in tags if isinstance(entry, dict) and entry.get("name") == TAG),
            None,
        ) if isinstance(tags, list) else None
        if match is None:
            raise ModelUnavailable("Exact Q8_0 tag is not installed locally")
        digest = match.get("digest")
        size = match.get("size")
        if (
            not isinstance(digest, str)
            or not digest.startswith(Q8_OFFICIAL_DIGEST_PREFIX)
            or not isinstance(size, int)
            or not 1_400_000_000 <= size <= 1_900_000_000
        ):
            raise ModelUnavailable("Ollama tag does not match the official Q8_0 artifact")
        # This adapter may run in a tiny container while Ollama owns the weights
        # on Windows. Container cgroup headroom is not Windows model headroom.
        # Native Windows adapters keep a small host margin; all deployments must
        # pass the actual /api/chat load probe below.
        if os.name == "nt" and free_memory_bytes() < 512 * 1024**2:
            raise ModelUnavailable("Insufficient free physical RAM for Q8_0 loading")
        self.metadata.update(digest=digest, size_bytes=size, revision=f"ollama:{digest}")
        self.model = object()
        try:
            raw = self.generate("Reply with one JSON object: {\"ready\": true}.", {})
            if not isinstance(json.loads(raw), dict):
                raise ModelUnavailable("Q8_0 warm-up did not produce JSON")
        except (ModelUnavailable, ValueError):
            self.model = None
            raise
        self.metadata["loaded"] = True

    def generate(
        self, system: str, payload: dict[str, object], cancelled: threading.Event | None = None
    ) -> str:
        if self.model is None:
            raise ModelUnavailable("Q8_0 model has not passed the load probe")
        if not self.slots.acquire(blocking=False):
            raise ModelUnavailable("Model queue is full")
        deadline = time.monotonic() + self.settings.deadline
        stop = cancelled or threading.Event()
        acquired = False
        try:
            while not acquired:
                if stop.is_set() or time.monotonic() >= deadline:
                    raise ModelUnavailable("Inference queue deadline exceeded")
                acquired = self.lock.acquire(timeout=0.1)
            if stop.is_set():
                raise ModelUnavailable("Inference cancelled")
            value = self._json(
                "POST",
                "/api/chat",
                json={
                    "model": TAG,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                    ],
                    "format": "json",
                    "stream": False,
                    "keep_alive": self.settings.keep_alive,
                    "options": {
                        "num_ctx": self.settings.context,
                        "num_predict": self.settings.output,
                        "temperature": self.settings.temperature,
                    },
                },
            )
            if stop.is_set() or time.monotonic() >= deadline:
                raise ModelUnavailable("Inference deadline/cancellation reached")
            message = value.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise ModelUnavailable("Ollama returned no model content")
            self.last_metrics = {
                key: val
                for key in (
                    "load_duration", "total_duration", "prompt_eval_count",
                    "prompt_eval_duration", "eval_count", "eval_duration",
                )
                if isinstance((val := value.get(key)), int)
            }
            return content
        finally:
            if acquired:
                self.lock.release()
            self.slots.release()
