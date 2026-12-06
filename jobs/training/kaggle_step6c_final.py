# %% [markdown]
# # Step 6C: final Qwen2.5-3B-Instruct fine-tuning
# Run privately in Mussa's Kaggle account on a T4 GPU with Internet enabled.
# Final 192/48 train/validation exports; held-out 60 are evaluation only.
# Confirm instructor acceptance of the 3B checkpoint and Qwen Research License.


def main() -> None:
    # %%
    import subprocess
    import sys

    subprocess.check_call(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "transformers==4.53.2",
            "trl==0.19.1",
            "peft==0.16.0",
            "accelerate==1.8.1",
            "datasets==3.6.0",
            "bitsandbytes==0.50.2",
            "sentencepiece>=0.2,<0.3",
        ]
    )

    # %%
    import gc
    import json
    import os
    import statistics
    import subprocess
    import time
    from typing import Any

    os.environ["CUDA_VISIBLE_DEVICES"] = (
        "0"  # Kaggle T4 x2: keep 4-bit model and trainer on one GPU
    )
    from pathlib import Path

    # Kaggle-only GPU packages are deliberately absent from foundation CI.
    import torch  # type: ignore[import-not-found]
    from datasets import Dataset  # type: ignore[import-not-found]
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig  # type: ignore[import-not-found]
    from peft import LoraConfig, PeftModel, prepare_model_for_kbit_training  # type: ignore[import-not-found]
    from trl import SFTConfig, SFTTrainer  # type: ignore[import-not-found]

    print("torch", torch.__version__, "CUDA", torch.cuda.is_available())
    assert torch.cuda.is_available(), "Enable a Kaggle GPU accelerator before running"
    print("GPU", torch.cuda.get_device_name(0), "free/total bytes", torch.cuda.mem_get_info(0))
    print("Visible GPUs", torch.cuda.device_count())
    assert torch.cuda.device_count() == 1, "Expose only one GPU to the 4-bit trainer"
    WORK = Path("/kaggle/working/step6c")
    WORK.mkdir(parents=True, exist_ok=True)
    MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
    MAX_LENGTH = 4096
    EVAL_LIMIT = 60

    # %%
    matches = list(Path("/kaggle/input").glob("**/file_manifest.json"))
    assert len(matches) == 1, f"Attach exactly one private Step 6C dataset; found {len(matches)}"
    DATA = matches[0].parent

    def jsonl(path: Path) -> list[dict[str, Any]]:
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf8").splitlines()
            if line.strip()
        ]

    train_records = jsonl(DATA / "train.jsonl")
    validation_records = jsonl(DATA / "validation.jsonl")
    eval_records = jsonl(DATA / "test.jsonl")
    rubrics = json.loads((DATA / "rubrics-step5.json").read_text(encoding="utf8"))
    train_ideas = {r["idea_id"] for r in train_records}
    validation_ideas = {r["idea_id"] for r in validation_records}
    heldout_ideas = {r["idea_id"] for r in eval_records}
    assert train_ideas.isdisjoint(validation_ideas)
    assert train_ideas.isdisjoint(heldout_ideas) and validation_ideas.isdisjoint(heldout_ideas)
    assert len(eval_records) == 60
    assert len(train_records) == 192 and len(validation_records) == 48
    assert len({r["example_id"] for r in train_records}) == 192
    assert len({r["example_id"] for r in validation_records}) == 48
    assert len({r["example_id"] for r in eval_records}) == 60
    assert all(r["label_status"] == "human_verified" for r in train_records + validation_records)
    assert all("reviewer_name" in r for r in eval_records)
    assert all(
        [m["role"] for m in r["messages"]] == ["system", "user", "assistant"]
        for r in train_records + validation_records
    )
    print(
        "Dataset:",
        len(train_records),
        "human-verified train,",
        len(validation_records),
        "human-verified validation,",
        len(eval_records),
        "held-out evaluation only",
    )

    # %%
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=False)
    tokenizer.pad_token = tokenizer.eos_token

    def token_count(record: dict[str, Any]) -> int:
        return len(
            tokenizer.apply_chat_template(
                record["messages"], tokenize=True, add_generation_prompt=False
            )
        )

    train_lengths = [token_count(r) for r in train_records]
    validation_lengths = [token_count(r) for r in validation_records]
    print(
        "Token lengths train min/median/max:",
        min(train_lengths),
        statistics.median(train_lengths),
        max(train_lengths),
    )
    print(
        "Token lengths validation min/median/max:",
        min(validation_lengths),
        statistics.median(validation_lengths),
        max(validation_lengths),
    )
    assert max(train_lengths) <= MAX_LENGTH, (
        f"Training examples exceed MAX_LENGTH={MAX_LENGTH}; refusing to drop or truncate finalized records"
    )
    assert max(validation_lengths) <= MAX_LENGTH, (
        f"Validation examples exceed MAX_LENGTH={MAX_LENGTH}; refusing to drop or truncate finalized records"
    )
    train_fit = train_records
    validation_fit = validation_records
    print(
        "All finalized records retained; token lengths train max:",
        max(train_lengths),
        "validation max:",
        max(validation_lengths),
    )

    def prompt_completion(rows: list[dict[str, Any]]) -> Any:
        return Dataset.from_list(
            [{"prompt": r["messages"][:2], "completion": r["messages"][2:]} for r in rows]
        )

    train_ds = prompt_completion(train_fit)
    validation_ds = prompt_completion(validation_fit)

    # %%
    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        quantization_config=quant,
        torch_dtype=torch.float16,
        device_map={"": 0},
        trust_remote_code=False,
    )
    model.config.use_cache = False
    print(
        "Loaded original checkpoint in 4-bit for QLoRA; GPU bytes", torch.cuda.memory_allocated(0)
    )

    # %%
    def eval_system(record: dict[str, Any]) -> str:
        source_input = json.loads(record["messages"][1]["content"])
        dim = source_input["dimension"]
        rubric_version = source_input["rubric_version"]
        anchors = "; ".join(f"{i}: {x}" for i, x in enumerate(rubrics[dim]))
        return (
            f"Score only {dim} using {rubric_version}. Rubric levels: {anchors}. "
            f"{rubrics['abstention']} Return one JSON object with keys score, confidence, dimension, "
            "evidence_ids, supporting_quotes, abstained, reason, evidence_relevant, relevance_reason, "
            "features, gate_facts, mock, model, rubric_version. Use score null and abstained true when "
            "evidence is insufficient; otherwise score must be an integer 0-5. Use only input evidence IDs "
            "and exact quoted excerpts. Do not omit fields or add prose."
        )

    def generate_scores(
        active_model: Any, rows: list[dict[str, Any]], name: str
    ) -> list[dict[str, Any]]:
        active_model.eval()
        out = []
        for record in rows[:EVAL_LIMIT]:
            source_input = json.loads(record["messages"][1]["content"])
            messages = [
                {"role": "system", "content": eval_system(record)},
                {"role": "user", "content": json.dumps(source_input, ensure_ascii=False)},
            ]
            inputs = tokenizer.apply_chat_template(
                messages, add_generation_prompt=True, return_tensors="pt"
            ).to("cuda:0")
            start = time.perf_counter()
            with torch.inference_mode():
                generated = active_model.generate(
                    inputs,
                    max_new_tokens=1024,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                )
            seconds = time.perf_counter() - start
            new_tokens = int(generated.shape[-1] - inputs.shape[-1])
            raw = tokenizer.decode(
                generated[0][inputs.shape[-1] :], skip_special_tokens=True
            ).strip()
            try:
                prediction = json.loads(raw)
            except (ValueError, TypeError):
                prediction = None
            out.append(
                {
                    "example_id": record["example_id"],
                    "model": name,
                    "raw": raw,
                    "prediction": prediction,
                    "latency_seconds": seconds,
                    "generated_tokens": new_tokens,
                    "termination": "eos"
                    if generated[0][-1].item() == tokenizer.eos_token_id
                    else "length_or_other",
                }
            )
        (WORK / f"{name}_predictions.jsonl").write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out)
        )
        return out

    def metrics(
        predictions: list[dict[str, Any]],
        references: list[dict[str, Any]],
        name: str,
    ) -> dict[str, Any]:
        by_id = {r["example_id"]: r for r in references}
        errors = []
        within = []
        json_ok = 0
        citation_ok = 0
        abstain_pairs = []
        latencies = []
        for item in predictions:
            reference = by_id[item["example_id"]]
            gold_label = json.loads(reference["messages"][2]["content"])
            gold = gold_label["score"]
            pred = item.get("prediction")
            latency = item.get("latency_seconds")
            if latency is not None:
                latencies.append(latency)
            if not isinstance(pred, dict):
                continue
            json_ok += 1
            source_input = json.loads(reference["messages"][1]["content"])
            evidence = {e["evidence_id"]: e["quote"] for e in source_input.get("evidence", [])}
            ids = pred.get("evidence_ids", [])
            quotes = pred.get("supporting_quotes", [])
            valid = (
                isinstance(ids, list)
                and isinstance(quotes, list)
                and set(ids).issubset(evidence)
                and all(
                    isinstance(q, dict)
                    and q.get("evidence_id") in evidence
                    and isinstance(q.get("quote"), str)
                    and q["quote"] in evidence[q["evidence_id"]]
                    for q in quotes
                )
            )
            citation_ok += bool(valid)
            value = pred.get("score")
            abstain_pairs.append((value is None, gold is None))
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and gold is not None
                and 0 <= value <= 5
            ):
                delta = abs(value - gold)
                errors.append(delta)
                within.append(delta <= 1)
        return {
            "model": name,
            "reference": "human-reviewed Step 6B held-out labels; reviewer identity recorded in source CSV",
            "evaluated": len(predictions),
            "numeric_pairs": len(errors),
            "mae": sum(errors) / len(errors) if errors else None,
            "within_one": sum(within) / len(within) if within else None,
            "valid_json_rate": json_ok / len(predictions) if predictions else None,
            "valid_citation_rate": citation_ok / len(predictions) if predictions else None,
            "abstention_agreement": sum(a == b for a, b in abstain_pairs) / len(abstain_pairs)
            if abstain_pairs
            else None,
            "mean_latency_seconds": sum(latencies) / len(latencies) if latencies else None,
            "cost_usd_per_score": None,
        }

    base_predictions = generate_scores(model, eval_records, "base")
    base_metrics = metrics(base_predictions, eval_records, "base")
    print(base_metrics)

    # %%
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    lora = LoraConfig(
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
    )
    config = SFTConfig(
        output_dir=str(WORK / "checkpoints"),
        num_train_epochs=3,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=2e-4,
        fp16=True,
        bf16=False,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        max_length=MAX_LENGTH,
        completion_only_loss=True,
        packing=False,
        eval_strategy="steps",
        eval_steps=5,
        save_strategy="steps",
        save_steps=5,
        save_total_limit=3,
        logging_steps=1,
        optim="paged_adamw_8bit",
        report_to="none",
        seed=42,
        eos_token="<|im_end|>",
    )
    trainer = SFTTrainer(
        model=model,
        args=config,
        train_dataset=train_ds,
        eval_dataset=validation_ds,
        peft_config=lora,
        processing_class=tokenizer,
    )
    print("Trainable parameters:", trainer.model.print_trainable_parameters())

    # %%
    batch = next(iter(trainer.get_train_dataloader()))
    batch = {key: value.to("cuda:0") for key, value in batch.items() if torch.is_tensor(value)}
    trainer.model.train()
    with torch.autocast("cuda", dtype=torch.float16):
        smoke_loss = trainer.model(**batch).loss
    assert torch.isfinite(smoke_loss), "Non-finite smoke loss"
    smoke_loss.backward()
    trainer.model.zero_grad(set_to_none=True)
    del batch, smoke_loss
    torch.cuda.empty_cache()
    print("One-batch forward/backward smoke check passed; no optimizer step taken")

    # %%
    checkpoints = sorted(
        (WORK / "checkpoints").glob("checkpoint-*"), key=lambda path: int(path.name.split("-")[-1])
    )
    resume = str(checkpoints[-1]) if checkpoints else None
    print("Starting final training; resume checkpoint:", resume)
    result = trainer.train(resume_from_checkpoint=resume)
    trainer.save_state()
    ADAPTER = WORK / "adapter"
    trainer.model.save_pretrained(ADAPTER)
    tokenizer.save_pretrained(ADAPTER)
    (WORK / "train_result.json").write_text(
        json.dumps(
            {
                "train": result.metrics,
                "log_history": trainer.state.log_history,
                "settings": config.to_dict(),
            },
            default=str,
            indent=2,
        )
    )
    print("Training finished; adapter saved:", ADAPTER)

    # %%
    fine_predictions = generate_scores(trainer.model, eval_records, "fine_tuned")
    fine_metrics = metrics(fine_predictions, eval_records, "fine_tuned")
    comparison = {
        "reference_status": "Step 6B human-reviewed held-out evaluation; numerical metrics only on scored pairs",
        "training_counts": {
            "train": len(train_records),
            "validation": len(validation_records),
            "held_out": len(eval_records),
        },
        "held_out_used_for_training": False,
        "base": base_metrics,
        "fine_tuned": fine_metrics,
        "hosted_teacher": "not run; zero hosted inference calls",
    }
    (WORK / "comparison_final.json").write_text(json.dumps(comparison, indent=2))
    print(json.dumps(comparison, indent=2))

    # %%
    del trainer, model
    gc.collect()
    torch.cuda.empty_cache()
    base_fp16 = AutoModelForCausalLM.from_pretrained(
        MODEL_ID, torch_dtype=torch.float16, device_map={"": 0}, trust_remote_code=False
    )
    merged = PeftModel.from_pretrained(base_fp16, ADAPTER).merge_and_unload()
    MERGED = WORK / "merged_fp16"
    merged.save_pretrained(MERGED, safe_serialization=True)
    tokenizer.save_pretrained(MERGED)
    print("Merged FP16 model saved:", MERGED)

    # %%
    # GGUF conversion and Q8_0 quantization run on Kaggle after successful merging.
    repo = WORK / "llama.cpp"
    if not repo.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", "https://github.com/ggml-org/llama.cpp", str(repo)],
            check=True,
        )
    subprocess.run(
        ["cmake", "-S", str(repo), "-B", str(repo / "build"), "-DGGML_CUDA=OFF"], check=True
    )
    subprocess.run(
        ["cmake", "--build", str(repo / "build"), "--target", "llama-quantize", "-j", "2"],
        check=True,
    )
    f16 = WORK / "scorer-f16.gguf"
    q8 = WORK / "scorer-Q8_0.gguf"
    subprocess.run(
        [
            "python",
            str(repo / "convert_hf_to_gguf.py"),
            str(MERGED),
            "--outfile",
            str(f16),
            "--outtype",
            "f16",
        ],
        check=True,
    )
    subprocess.run(
        [str(repo / "build" / "bin" / "llama-quantize"), str(f16), str(q8), "Q8_0"], check=True
    )
    print("Q8_0 artifact:", q8, "bytes", q8.stat().st_size)

    # %%
    import hashlib

    artifact_paths = [
        WORK / "train_result.json",
        WORK / "base_predictions.jsonl",
        WORK / "fine_tuned_predictions.jsonl",
        WORK / "comparison_final.json",
        q8,
    ]
    artifact_paths += sorted((WORK / "adapter").rglob("*"))
    artifact_manifest = []
    for path in artifact_paths:
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            artifact_manifest.append(
                {
                    "path": str(path.relative_to(WORK)),
                    "bytes": path.stat().st_size,
                    "sha256": digest,
                }
            )
    (WORK / "artifact_manifest.json").write_text(
        json.dumps({"artifacts": artifact_manifest}, indent=2)
    )
    print(
        "Final artifact manifest saved:",
        WORK / "artifact_manifest.json",
        "files:",
        len(artifact_manifest),
    )


if __name__ == "__main__":
    main()
