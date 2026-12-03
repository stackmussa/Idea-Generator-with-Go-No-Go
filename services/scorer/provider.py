"""The only model loader. Original BF16 Qwen, explicit device, no automatic downloads."""

import ctypes
import importlib
import json
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "config/model-qwen-base.json").read_text(encoding="utf-8"))
MODEL: str = MANIFEST["model"]
REVISION: str = MANIFEST["revision"]
PARAMETERS: int = MANIFEST["parameters"]
Q8_TAG: str = MANIFEST["ollama"]["tag"]
Q8_DIGEST: str = MANIFEST["ollama"]["digest"]
Q8_SIZE: int = MANIFEST["ollama"]["size_bytes"]
Q8_ARCHITECTURE: str = MANIFEST["ollama"]["architecture"]
Q8_QUANTIZATION: str = MANIFEST["ollama"]["quantization"]
MODEL_CONTRACT = "scorer-model.v1"


def free_memory_bytes() -> int:
    if os.name == "nt":

        class Status(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("load", ctypes.c_ulong),
                *[
                    (name, ctypes.c_ulonglong)
                    for name in (
                        "total",
                        "available",
                        "total_page",
                        "available_page",
                        "total_virtual",
                        "available_virtual",
                        "extended",
                    )
                ],
            ]

        value = Status()
        value.length = ctypes.sizeof(value)
        # ctypes exposes windll only on Windows; dynamic lookup keeps Linux's
        # type stubs valid while this branch remains Windows-only at runtime.
        getattr(ctypes, "windll").kernel32.GlobalMemoryStatusEx(ctypes.byref(value))
        return int(value.available)
    available = 0
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            available = int(line.split()[1]) * 1024
            break
    # Container headroom can be much smaller than the host's MemAvailable.
    for limit_path, usage_path in (
        ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
        (
            "/sys/fs/cgroup/memory/memory.limit_in_bytes",
            "/sys/fs/cgroup/memory/memory.usage_in_bytes",
        ),
    ):
        try:
            limit = Path(limit_path).read_text().strip()
            if limit != "max":
                available = min(available, max(0, int(limit) - int(Path(usage_path).read_text())))
        except (OSError, ValueError):
            continue
    return available


@dataclass(frozen=True)
class ModelSettings:
    name: str = MODEL
    revision: str = REVISION
    device: str = "cpu"
    dtype: str = "bfloat16"
    quantization: str = "none"
    context: int = 2048
    output: int = 256
    deadline: float = 90

    def __post_init__(self) -> None:
        if self.name != MODEL or self.revision != REVISION:
            raise ValueError("Only the pinned official Qwen checkpoint is authorized")
        if self.dtype != "bfloat16" or self.quantization != "none":
            raise ValueError("Native BF16 only; quantization/dtype substitution is forbidden")
        if self.device not in {"cpu", "cuda:0"}:
            raise ValueError("Choose cpu or cuda:0 explicitly")
        if not 256 <= self.context <= 2048 or not 64 <= self.output <= 256:
            raise ValueError("Context/output exceed the initial low-memory profile")
        if not 1 <= self.deadline <= 300:
            raise ValueError("Invalid inference deadline")
        if os.getenv("MODEL_DO_SAMPLE", "false").lower() != "false":
            raise ValueError("Deterministic generation is required")
        if os.getenv("MODEL_MAX_CONCURRENT_REQUESTS", "1") != "1":
            raise ValueError("Only one model inference may run at a time")

    @classmethod
    def from_env(cls) -> "ModelSettings":
        return cls(
            name=os.getenv("MODEL_NAME") or MODEL,
            revision=os.getenv("MODEL_REVISION") or REVISION,
            device=os.getenv("MODEL_DEVICE", "cpu"),
            dtype=os.getenv("MODEL_DTYPE", "bfloat16"),
            quantization=os.getenv("MODEL_QUANTIZATION", "none"),
            context=int(os.getenv("MODEL_CONTEXT_LENGTH", "2048")),
            output=int(os.getenv("MODEL_MAX_NEW_TOKENS", "256")),
            deadline=float(os.getenv("MODEL_TIMEOUT_SECONDS", "90")),
        )


class ModelUnavailable(RuntimeError):
    pass


class NativeQwen:
    def __init__(self, settings: ModelSettings) -> None:
        self.settings = settings
        self.model: Any = None
        self.tokenizer: Any = None
        self.torch: Any = None
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(4)  # one running, at most three waiting
        self.metadata: dict[str, object] = {
            "contract": MODEL_CONTRACT,
            "provider": "bf16",
            "model": MODEL,
            "revision": REVISION,
            "dtype": "bfloat16",
            "quantization": "none",
            "loaded": False,
            "fine_tuned": False,
            "device": settings.device,
            "context": settings.context,
            "max_new_tokens": settings.output,
        }

    def load(self) -> None:
        if self.model is not None:
            return
        if self.settings.device == "cpu" and free_memory_bytes() < 8 * 1024**3:
            raise ModelUnavailable(
                "At least 8 GiB free physical RAM is required for model-only CPU loading"
            )
        torch = importlib.import_module("torch")
        transformers = importlib.import_module("transformers")
        if self.settings.device == "cuda:0":
            if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(
                including_emulation=False
            ):
                raise ModelUnavailable("Selected GPU does not support native BF16")
            if torch.cuda.mem_get_info()[0] < 8 * 1024**3:
                raise ModelUnavailable("Insufficient GPU memory")
        device = torch.device(self.settings.device)
        # A real operation, not a CPU/GPU name heuristic. No dtype fallback.
        probe = torch.ones((16, 16), dtype=torch.bfloat16, device=device)
        if (probe @ probe).dtype != torch.bfloat16:
            raise ModelUnavailable("Native BF16 forward probe failed")
        cache = os.getenv("HF_HOME", str(ROOT / "models/weights/huggingface"))
        common = {
            "revision": REVISION,
            "trust_remote_code": False,
            "local_files_only": True,
            "cache_dir": cache,
        }
        tokenizer = transformers.AutoTokenizer.from_pretrained(MODEL, **common)
        model = transformers.AutoModelForCausalLM.from_pretrained(
            MODEL,
            **common,
            dtype=torch.bfloat16,
            use_safetensors=True,
            low_cpu_mem_usage=True,
            device_map={"": self.settings.device},
        ).eval()
        if (
            getattr(model.config, "quantization_config", None)
            or getattr(model, "is_loaded_in_4bit", False)
            or getattr(model, "is_loaded_in_8bit", False)
            or any(p.dtype != torch.bfloat16 for p in model.parameters())
            or any(
                type(module).__module__.startswith(
                    ("bitsandbytes", "auto_gptq", "awq", "torch.ao.nn.quantized")
                )
                for module in model.modules()
            )
        ):
            raise ModelUnavailable("Loaded parameters are not original unquantized BF16")
        if getattr(model.config, "_commit_hash", None) != REVISION:
            raise ModelUnavailable("Loaded checkpoint revision could not be verified")
        if sum(p.numel() for p in model.parameters()) != PARAMETERS:
            raise ModelUnavailable("Loaded checkpoint parameter count does not match the manifest")
        self.model, self.tokenizer, self.torch = model, tokenizer, torch
        self.metadata.update(
            loaded=True,
            parameter_count=sum(p.numel() for p in model.parameters()),
            torch_version=torch.__version__,
            transformers_version=transformers.__version__,
        )

    def generate(
        self, system: str, payload: dict[str, object], cancelled: threading.Event | None = None
    ) -> str:
        if self.model is None:
            raise ModelUnavailable("Base model is not loaded")
        if not self.slots.acquire(blocking=False):
            raise ModelUnavailable("Model queue is full")
        deadline = time.monotonic() + self.settings.deadline
        acquired = False
        stop = cancelled or threading.Event()
        try:
            while not acquired:
                if stop.is_set() or time.monotonic() >= deadline:
                    raise ModelUnavailable("Inference queue deadline exceeded")
                acquired = self.lock.acquire(timeout=0.1)
            transformers = importlib.import_module("transformers")
            stopping_base: Any = transformers.StoppingCriteria

            class Deadline(stopping_base):  # type: ignore[misc]
                def __call__(self, *args: object, **kwargs: object) -> bool:
                    return stop.is_set() or time.monotonic() >= deadline

            text = self.tokenizer.apply_chat_template(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
                tokenize=False,
                add_generation_prompt=True,
            )
            inputs = self.tokenizer(text, return_tensors="pt").to(self.settings.device)
            if inputs.input_ids.shape[-1] + self.settings.output > self.settings.context:
                raise ModelUnavailable(
                    "context_budget_exceeded: evidence cannot be silently truncated"
                )
            with self.torch.inference_mode():
                output = self.model.generate(
                    **inputs,
                    max_new_tokens=self.settings.output,
                    do_sample=False,
                    stopping_criteria=transformers.StoppingCriteriaList([Deadline()]),
                    pad_token_id=self.tokenizer.eos_token_id,
                )
            if stop.is_set() or time.monotonic() >= deadline:
                raise ModelUnavailable("Inference deadline/cancellation reached")
            return str(
                self.tokenizer.decode(
                    output[0, inputs.input_ids.shape[-1] :], skip_special_tokens=True
                )
            )
        finally:
            if acquired:
                self.lock.release()
            self.slots.release()
