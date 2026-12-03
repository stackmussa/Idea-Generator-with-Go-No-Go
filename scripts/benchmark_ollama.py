"""Measure the approved local Ollama artifact without loading a second copy."""

import argparse
import importlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.scorer.ollama import OllamaQwen, OllamaSettings  # noqa: E402
from services.scorer.provider import Q8_SIZE, ModelUnavailable, free_memory_bytes  # noqa: E402

GIB = 1024**3
MIN_HEADROOM = int(1.5 * GIB)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "output/step5/qwen3b-model.json")
    args = parser.parse_args()
    runtime = OllamaQwen(OllamaSettings())
    free_before = free_memory_bytes()
    report: dict[str, Any] = {
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "status": "BLOCKED",
        "host_free_before_bytes": free_before,
        "target_headroom_bytes": MIN_HEADROOM,
        "model": runtime.metadata,
        "warm": [],
    }
    finished = threading.Event()
    samples: list[tuple[int, int | None]] = []

    def sample() -> None:
        try:
            psutil = importlib.import_module("psutil")
        except ImportError:
            psutil = None
        while not finished.is_set():
            rss = None
            if psutil is not None:
                rss = sum(
                    p.info["memory_info"].rss
                    for p in psutil.process_iter(["name", "memory_info"])
                    if (p.info["name"] or "").lower().startswith("ollama")
                    and p.info["memory_info"] is not None
                )
            samples.append((free_memory_bytes(), rss))
            finished.wait(0.5)

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    try:
        if os.name == "nt" and free_before < Q8_SIZE + MIN_HEADROOM:
            raise ModelUnavailable("Below artifact size plus the 1.5 GiB Windows headroom target")
        running = runtime.client.get("/api/ps")
        running.raise_for_status()
        if running.json().get("models"):
            raise ModelUnavailable("A model is loaded. Start this cold benchmark with an idle Ollama")
        version = runtime.client.get("/api/version")
        version.raise_for_status()
        report["ollama_version"] = version.json().get("version")
        start = time.perf_counter()
        runtime.load()
        report["cold"] = {"elapsed_seconds": time.perf_counter() - start, **runtime.last_metrics}
        report["status"] = "FAIL"
        for _ in range(3):
            if free_memory_bytes() < MIN_HEADROOM:
                raise ModelUnavailable("Windows free RAM fell below the 1.5 GiB target")
            prompt = 'Return exactly this JSON: {"status":"ok","numbers":[1,2,3,4,5]}.'
            start = time.perf_counter()
            value = json.loads(runtime.generate(prompt, {}))
            metrics = runtime.last_metrics
            report["warm"].append({
                "elapsed_seconds": time.perf_counter() - start,
                "valid": value == {"status": "ok", "numbers": [1, 2, 3, 4, 5]},
                "tokens_per_second": (
                    metrics.get("eval_count", 0) * 1e9 / metrics["eval_duration"]
                    if metrics.get("eval_duration") else None
                ),
                **metrics,
            })
        report["status"] = "PASS" if all(item["valid"] for item in report["warm"]) else "FAIL"
    except (httpx.HTTPError, OSError, ValueError, RuntimeError) as error:
        report["error"] = str(error)
    finally:
        finished.set()
        sampler.join()
        report["minimum_host_free_bytes"] = min((x[0] for x in samples), default=free_before)
        report["peak_ollama_working_set_bytes"] = max(
            (x[1] for x in samples if x[1] is not None), default=None
        )
        runtime.close()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['status']}: {args.output}")
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
