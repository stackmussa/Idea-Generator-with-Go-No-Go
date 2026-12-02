"""Explicit opt-in, model-only BF16 benchmark, usable in a Kaggle notebook cell.

No weights are downloaded unless --download is supplied. This is not a live app
integration test and cannot establish full Step 5 acceptance.
"""

import argparse
import importlib
import json
import os
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.scorer.provider import MODEL, REVISION, ModelSettings, NativeQwen, free_memory_bytes  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=["cpu", "cuda:0"], required=True)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Explicitly authorize ~3 GB original weight download",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "output/step5/model-benchmark.json")
    args = parser.parse_args()
    report: dict[str, Any] = {
        "status": "NOT_VERIFIED",
        "model": MODEL,
        "revision": REVISION,
        "dtype": "bfloat16",
        "quantization": "none",
        "live_application_e2e": "NOT_VERIFIED",
        "free_ram_before_bytes": free_memory_bytes(),
    }
    stop = threading.Event()
    monitor: threading.Thread | None = None
    started = time.monotonic()
    try:
        if args.device == "cpu" and free_memory_bytes() < 5 * 1024**3:
            raise RuntimeError("Model-only CPU benchmark requires at least 5 GiB free physical RAM")
        torch = importlib.import_module("torch")
        if args.device == "cuda:0" and (
            not torch.cuda.is_available()
            or not torch.cuda.is_bf16_supported(including_emulation=False)
        ):
            raise RuntimeError(
                "Selected GPU does not support native BF16; no dtype fallback is allowed"
            )
        psutil = importlib.import_module("psutil")
        process = psutil.Process()
        peak = {"rss_bytes": 0, "min_free_ram_bytes": free_memory_bytes()}
        peak["rss_bytes"] = process.memory_info().rss
        report["memory"] = peak
        swap_before = psutil.swap_memory().sout

        def sample() -> None:
            while not stop.wait(0.1):
                peak["rss_bytes"] = max(peak["rss_bytes"], process.memory_info().rss)
                peak["min_free_ram_bytes"] = min(peak["min_free_ram_bytes"], free_memory_bytes())

        monitor = threading.Thread(target=sample, daemon=True)
        monitor.start()
        if args.download:
            import shutil

            cache = Path(os.getenv("HF_HOME", str(ROOT / "models/weights/huggingface")))
            cache.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(cache).free < 8 * 1024**3:
                raise RuntimeError("At least 8 GiB disk headroom required before download")
            hub = importlib.import_module("huggingface_hub")
            hub.snapshot_download(
                MODEL,
                revision=REVISION,
                cache_dir=str(cache),
                allow_patterns=["*.safetensors", "*.json", "*.jinja", "merges.txt", "vocab.json"],
            )
        runtime = NativeQwen(ModelSettings(device=args.device))
        runtime.load()
        report["metadata"] = runtime.metadata
        report["load_seconds"] = time.monotonic() - started
        inference = time.monotonic()
        raw = runtime.generate(
            "Return JSON only, with key result and value 2. No tools or other keys.",
            {"question": "1+1"},
        )
        parsed = json.loads(raw)
        if parsed != {"result": 2}:
            raise ValueError("Basic JSON generation probe did not meet the strict contract")
        # Explicit fictional fixture for adapter validation only. It is never
        # ingested into M6, persisted as an evaluation or represented as market data.
        from fastapi.testclient import TestClient
        from pydantic import HttpUrl
        from services.scorer.base import create_base_app
        from shared.contracts import IdeaInput, StudentProfileResponse
        from shared.decision import BaseScoreRequest, DIMENSIONS
        from shared.evidence import EvidenceItem
        from shared.scoring import DimensionScore

        fixture = EvidenceItem(
            evidence_id="benchmark_fixture#c0",
            card_id="benchmark_fixture",
            quote="Fictional benchmark interview: students cannot export offline schedules and repeatedly lose access when the campus network fails.",
            source="isolated_benchmark_fixture",
            url=HttpUrl("https://example.com/fictional-benchmark"),
            retrieved_at=datetime.now(UTC),
            synthetic=False,
        )
        profile = StudentProfileResponse(
            user_id=UUID(int=1),
            skills=["Python", "SQL", "Git", "React", "Testing"],
            interests=["Education"],
            hours_per_week=10,
            weeks_available=12,
            team_size=2,
            compute="free_gpu",
            goal="portfolio",
            profile_version=1,
            updated_at=datetime.now(UTC),
        )
        scored = []
        with TestClient(create_base_app(runtime)) as client:
            for dimension in DIMENSIONS:
                before = time.monotonic()
                body = BaseScoreRequest(
                    profile=profile,
                    idea=IdeaInput(
                        title="Fictional offline planner",
                        text="A local schedule export tool for university students",
                    ),
                    evidence=[fixture],
                    features={
                        "available_team_person_hours": 240,
                        "estimated_team_person_hours": 60,
                    },
                    dimension=dimension,
                    rubric_version=f"{dimension}@step5.v1",
                )
                response = client.post("/score", json=body.model_dump(mode="json"))
                if response.status_code != 200:
                    raise ValueError(
                        f"Production /score failed for {dimension} with HTTP {response.status_code}; inspect context/JSON support"
                    )
                value = DimensionScore.model_validate(response.json())
                scored.append(
                    {
                        "dimension": dimension,
                        "seconds": time.monotonic() - before,
                        "abstained": value.abstained,
                        "evidence_ids": value.evidence_ids,
                        "model": value.model,
                    }
                )
        report["scoring_adapter_cases"] = scored
        report["fixture_kind"] = "fictional_isolated_probe_not_market_evidence"
        report.update(
            status="MODEL_PROBE_PASSED",
            metadata=runtime.metadata,
            inference_seconds=time.monotonic() - inference,
            memory=peak,
            swap_out_delta_bytes=max(0, psutil.swap_memory().sout - swap_before),
            parameter_dtypes=sorted({str(p.dtype) for p in runtime.model.parameters()}),
        )
        report["swap_counter_supported"] = os.name != "nt"
        if args.device == "cuda:0":
            report["peak_gpu_allocated_bytes"] = torch.cuda.max_memory_allocated()
        if peak["min_free_ram_bytes"] < 512 * 1024**2 or report["swap_out_delta_bytes"]:
            report["status"] = "UNSAFE_MEMORY_PRESSURE"
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        report["reason"] = str(error)
    finally:
        stop.set()
        if monitor:
            monitor.join(timeout=1)
        report["total_seconds"] = time.monotonic() - started
        report["free_ram_after_bytes"] = free_memory_bytes()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
    if report["status"] != "MODEL_PROBE_PASSED":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
