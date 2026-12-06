from typing import Any
# %% [markdown]
# # Step 6C: preliminary Qwen2.5-3B-Instruct fine-tuning
# Run privately in Mussa's Kaggle account on a T4 GPU with Internet enabled.
# The 77/17 training/validation records are unverified teacher drafts. The 60
# held-out AI judgments are preliminary evaluation references, never training.
# Confirm instructor acceptance of the 3B checkpoint and Qwen Research License.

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
import gc  # noqa: E402 - Kaggle dependencies are installed in the preceding cell.
import json  # noqa: E402
import os  # noqa: E402
import statistics  # noqa: E402
import time  # noqa: E402

os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # Kaggle T4 x2: keep 4-bit model and trainer on one GPU
from pathlib import Path  # noqa: E402
import torch  # type: ignore[import-not-found]  # noqa: E402
from datasets import Dataset  # type: ignore[import-not-found]  # noqa: E402
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig  # type: ignore[import-not-found]  # noqa: E402
from peft import LoraConfig, PeftModel, prepare_model_for_kbit_training  # type: ignore[import-not-found]  # noqa: E402
from trl import SFTConfig, SFTTrainer  # type: ignore[import-not-found]  # noqa: E402

print("torch", torch.__version__, "CUDA", torch.cuda.is_available())
assert torch.cuda.is_available(), "Enable a Kaggle GPU accelerator before running"
print("GPU", torch.cuda.get_device_name(0), "free/total bytes", torch.cuda.mem_get_info(0))
print("Visible GPUs", torch.cuda.device_count())
assert torch.cuda.device_count() == 1, "Expose only one GPU to the 4-bit trainer"
WORK = Path("/kaggle/working/step6c")
WORK.mkdir(parents=True, exist_ok=True)
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
MAX_LENGTH = 2048
EVAL_LIMIT = 12  # fast preliminary comparison; use 60 after training if time permits

# %%
matches = list(Path("/kaggle/input").glob("**/file_manifest.json"))
assert len(matches) == 1, f"Attach exactly one private Step 6C dataset; found {len(matches)}"
DATA = matches[0].parent


def jsonl(path: Any) -> Any:
    return [
        json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()
    ]


train_records = jsonl(DATA / "train.jsonl")
validation_records = jsonl(DATA / "validation.jsonl")
eval_records = jsonl(DATA / "ai_reviewed_heldout_proposals.jsonl")
rubrics = json.loads((DATA / "rubrics-step5.json").read_text(encoding="utf8"))
train_ideas = {r["idea_id"] for r in train_records}
validation_ideas = {r["idea_id"] for r in validation_records}
heldout_ideas = {r["idea_id"] for r in eval_records}
assert train_ideas.isdisjoint(validation_ideas)
assert train_ideas.isdisjoint(heldout_ideas) and validation_ideas.isdisjoint(heldout_ideas)
assert len(eval_records) == 60
assert all(
    r["label_status"] == "unverified_teacher_draft" for r in train_records + validation_records
)
assert all(r["ai_review_status"] == "proposed_pending_human_confirmation" for r in eval_records)
assert all(
    [m["role"] for m in r["messages"]] == ["system", "user", "assistant"]
    for r in train_records + validation_records
)
print(
    "Dataset:",
    len(train_records),
    "train,",
    len(validation_records),
    "validation,",
    len(eval_records),
    "AI-reviewed held-out",
)

# %%
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=False)
tokenizer.pad_token = tokenizer.eos_token


def token_count(record: Any) -> Any:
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
train_fit = [r for r, n in zip(train_records, train_lengths) if n <= MAX_LENGTH]
validation_fit = [r for r, n in zip(validation_records, validation_lengths) if n <= MAX_LENGTH]
print(
    "Over-length rows excluded without truncation:",
    len(train_records) - len(train_fit),
    len(validation_records) - len(validation_fit),
)
assert len(train_fit) >= 12 and len(validation_fit) >= 3, (
    "Too few intact records at selected sequence length"
)


def prompt_completion(rows: Any) -> Any:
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
print("Loaded original checkpoint in 4-bit for QLoRA; GPU bytes", torch.cuda.memory_allocated(0))


# %%
def eval_system(record: Any) -> Any:
    dim = record["dimension"]
    anchors = "; ".join(f"{i}: {x}" for i, x in enumerate(rubrics[dim]))
    return f"Score only {dim} using {record['rubric_version']}. Rubric levels: {anchors}. {rubrics['abstention']} Reply with one M10 JSON object only."


def generate_scores(active_model: Any, rows: Any, name: Any) -> Any:
    active_model.eval()
    out = []
    for record in rows[:EVAL_LIMIT]:
        messages = [
            {"role": "system", "content": eval_system(record)},
            {"role": "user", "content": json.dumps(record["input"], ensure_ascii=False)},
        ]
        inputs = tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt"
        ).to("cuda:0")
        start = time.perf_counter()
        with torch.inference_mode():
            generated = active_model.generate(
                inputs, max_new_tokens=300, do_sample=False, pad_token_id=tokenizer.eos_token_id
            )
        seconds = time.perf_counter() - start
        raw = tokenizer.decode(generated[0][inputs.shape[-1] :], skip_special_tokens=True).strip()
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
            }
        )
    (WORK / f"{name}_predictions.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out)
    )
    return out


def metrics(predictions: Any, references: Any, name: Any) -> Any:
    by_id = {r["example_id"]: r for r in references}
    errors = []
    within = []
    json_ok = 0
    citation_ok = 0
    abstain_pairs = []
    latencies = []
    for item in predictions:
        reference = by_id[item["example_id"]]
        gold = reference["ai_proposed_label"]["score"]
        pred = item.get("prediction")
        latency = item.get("latency_seconds")
        if latency is not None:
            latencies.append(latency)
        if not isinstance(pred, dict):
            continue
        json_ok += 1
        evidence = {e["evidence_id"]: e["quote"] for e in reference["evidence"]}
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
        "reference": "AI-proposed; preliminary, not human-confirmed",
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
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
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
print("Starting full preliminary training; resume checkpoint:", resume)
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
hosted = [
    {"example_id": r["example_id"], "prediction": r["teacher_draft_label"], "latency_seconds": None}
    for r in eval_records
    if r["teacher_draft_label"]
]
hosted_metrics = metrics(hosted, eval_records, "hosted_teacher_saved_drafts")
comparison = {
    "reference_status": "AI-reviewed preliminary; human confirmation pending",
    "base": base_metrics,
    "fine_tuned": fine_metrics,
    "hosted_teacher": hosted_metrics,
}
(WORK / "comparison_preliminary.json").write_text(json.dumps(comparison, indent=2))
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
subprocess.run(["cmake", "-S", str(repo), "-B", str(repo / "build"), "-DGGML_CUDA=OFF"], check=True)
subprocess.run(
    ["cmake", "--build", str(repo / "build"), "--target", "llama-quantize", "-j", "2"], check=True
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
