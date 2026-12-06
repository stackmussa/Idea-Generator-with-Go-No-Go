"""Bounded local Ollama adapter for the artifact pinned in the model manifest."""

import json
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from services.scorer.provider import (
    MODEL,
    MODEL_CONTRACT,
    PARAMETERS,
    Q8_ARCHITECTURE,
    Q8_DIGEST,
    Q8_QUANTIZATION,
    Q8_SIZE,
    Q8_TAG,
    ModelUnavailable,
    free_memory_bytes,
)

TAG = Q8_TAG
TRIAL = json.loads((Path(__file__).resolve().parents[2] / "config/model-qwen-step6c-trial.json").read_text())
TRIAL_TAG = TRIAL["tag"]
FINAL = json.loads((Path(__file__).resolve().parents[2] / "config/model-qwen-step6c-final.json").read_text())
FINAL_TAG = FINAL["tag"]
logger = logging.getLogger("uvicorn.error.scorer")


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
        if self.tag not in {TAG, TRIAL_TAG, FINAL_TAG}:
            raise ValueError("Ollama tag must match a pinned artifact manifest")
        if os.getenv("MODEL_MAX_CONCURRENT_REQUESTS", "1") != "1":
            raise ValueError("Only one model inference may run at a time")
        if not 256 <= self.context <= 2048 or not 64 <= self.output <= 256:
            raise ValueError("Ollama context/output exceed the local profile")
        if not 1 <= self.deadline <= 300 or not 0 <= self.temperature <= 0.3:
            raise ValueError("Invalid local inference budget")
        if self.keep_alive not in {"0", "1m", "5m", "10m"}:
            raise ValueError("Invalid bounded model residency")

    @classmethod
    def from_env(cls) -> "OllamaSettings":
        variant = os.getenv("SCORER_MODEL_VARIANT", "base")
        if variant not in {"base", "trial", "final"}:
            raise ValueError("Unknown scorer model variant")
        selected = {"base": TAG, "trial": TRIAL_TAG, "final": FINAL_TAG}[variant]
        configured = os.getenv("OLLAMA_MODEL_TAG") or selected
        if configured != selected:
            raise ValueError("Ollama tag does not match selected scorer variant")
        return cls(
            endpoint=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"),
            tag=configured,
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
        manifests = {TAG: None, TRIAL_TAG: TRIAL, FINAL_TAG: FINAL}
        manifest = manifests[settings.tag]
        self.expected_digest = manifest["digest"] if manifest else Q8_DIGEST
        self.expected_size = manifest["size_bytes"] if manifest else Q8_SIZE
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
            "contract": MODEL_CONTRACT,
            "model": MODEL,
            "tag": settings.tag,
            "provider": "ollama",
            "dtype": "int8",
            "quantization": Q8_QUANTIZATION,
            "loaded": False,
            "fine_tuned": settings.tag != TAG,
            "context": settings.context,
            "max_new_tokens": settings.output,
            "temperature": settings.temperature,
            "parameter_count": PARAMETERS,
            "architecture": Q8_ARCHITECTURE,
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
            and entry.get("name") == self.settings.tag
            and entry.get("digest") == self.expected_digest
            and entry.get("size") == self.expected_size
            for entry in tags
        )

    def load(self) -> None:
        if self.model is not None:
            return
        shown = self._json("POST", "/api/show", json={"model": self.settings.tag})
        details = shown.get("details")
        if not isinstance(details, dict) or any(
            details.get(key) != expected
            for key, expected in (
                ("format", "gguf"),
                ("family", Q8_ARCHITECTURE),
                ("quantization_level", Q8_QUANTIZATION),
            )
        ):
            raise ModelUnavailable("Installed Ollama format, family or quantization does not match")
        info = shown.get("model_info")
        if (
            not isinstance(info, dict)
            or info.get("general.architecture") != Q8_ARCHITECTURE
            or info.get("general.parameter_count") != PARAMETERS
        ):
            raise ModelUnavailable("Installed Ollama architecture or parameter count does not match")
        tags = self._json("GET", "/api/tags").get("models")
        match = next(
            (entry for entry in tags if isinstance(entry, dict) and entry.get("name") == self.settings.tag),
            None,
        ) if isinstance(tags, list) else None
        if match is None:
            raise ModelUnavailable("Exact Q8_0 tag is not installed locally")
        digest = match.get("digest")
        size = match.get("size")
        if digest != self.expected_digest or size != self.expected_size:
            raise ModelUnavailable("Ollama tag does not match the pinned Q8_0 artifact")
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
            if json.loads(raw) != {"ready": True}:
                raise ModelUnavailable("Q8_0 warm-up did not return the requested JSON")
        except (ModelUnavailable, ValueError):
            self.model = None
            raise
        self.metadata["loaded"] = True

    def generate(
        self,
        system: str,
        payload: dict[str, object],
        cancelled: threading.Event | None = None,
        *,
        output_schema: dict[str, Any] | None = None,
    ) -> str:
        if self.model is None:
            raise ModelUnavailable("Q8_0 model has not passed the load probe")
        if not self.slots.acquire(blocking=False):
            raise ModelUnavailable("Model queue is full")
        queued_at = time.monotonic()
        deadline = queued_at + self.settings.deadline
        stop = cancelled or threading.Event()
        acquired = False
        try:
            while not acquired:
                if stop.is_set() or time.monotonic() >= deadline:
                    raise ModelUnavailable("Inference queue deadline exceeded")
                acquired = self.lock.acquire(timeout=0.1)
            started_at = time.monotonic()
            remaining = deadline - started_at
            if stop.is_set() or remaining <= 0:
                raise ModelUnavailable("Inference queue deadline exceeded or cancelled")
            value = self._json(
                "POST",
                "/api/chat",
                timeout=httpx.Timeout(remaining, connect=3, write=3, pool=3),
                json={
                    "model": self.settings.tag,
                    "messages": [
                        {"role": "system", "content": system},
                        {
                            "role": "user",
                            "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                        },
                    ],
                    "format": output_schema or "json",
                    "stream": False,
                    "truncate": False,
                    "shift": False,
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
            metrics = {
                key: val
                for key in (
                    "load_duration", "total_duration", "prompt_eval_count",
                    "prompt_eval_duration", "eval_count", "eval_duration",
                )
                if isinstance((val := value.get(key)), int)
            }
            self.last_metrics = metrics
            logger.info(
                "Ollama inference queue_ms=%d duration_ms=%d metrics=%s",
                round((started_at - queued_at) * 1000),
                round((time.monotonic() - started_at) * 1000),
                metrics,
            )
            prompt_count = value.get("prompt_eval_count")
            if isinstance(prompt_count, int) and prompt_count + self.settings.output > self.settings.context:
                raise ModelUnavailable("context_budget_exceeded: prompt and response do not fit")
            if value.get("done_reason") == "length":
                raise ValueError("Model hit the output budget before completing its response")
            message = value.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise ModelUnavailable("Ollama returned no model content")
            return content
        finally:
            if acquired:
                self.lock.release()
            self.slots.release()
