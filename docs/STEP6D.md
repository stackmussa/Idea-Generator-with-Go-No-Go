# Step 6D — model integration and hosted fallback (2026-12-05)

## Actual comparison and output diagnosis

Kaggle [saved notebook version 2](https://www.kaggle.com/code/mussaraza/scd-step-6c-preliminary-qwen2-5-3b-qlora/output?scriptVersionId=378467331) compared 12 held-out examples using **AI-proposed, unconfirmed references**. Base output parsed as JSON on 11/12; fine-tuned output parsed on 7/12. Their numerical subsets differed: base 6 pairs at MAE 1.5, fine-tuned 5 pairs at MAE 0.6. Neither MAE is a comparable, human-verified M10 score. The full fine-tuned prediction file was read in the Kaggle browser (12 records, 7 parseable raw JSON and 5 malformed). All five malformed responses end mid-string or mid-object, consistent with output truncation under the notebook's 300-new-token limit; the saved file lacks decoder stop reasons, so this is a strong inference rather than a proven stop cause. The user's two downloaded JSONL files each contain only the same first preview record; a prior per-file browser download attempt yielded no complete local file. The complete remote base file was not retrieved.

The GGUF at `data/local/finetune/downloaded from kaggle/scorer-Q8_0.gguf` is 3,285,475,872 bytes, SHA-256 `046ec82c8f7065f6852c3075f4e56bb78b41affa39d6df90fcd964277c9f7191`. Ollama has a separate `scd-step6c-q8:trial` tag (digest `8e744f529e9f46d1100005bd95beffa6ac4be7cd97b6f05288e9894974ec67b5`); the original `qwen2.5:3b-instruct-q8_0` remains. Both passed a bounded JSON warm-up. One identical M10-style scoring probe per tag failed strict M10 semantics: trial returned an unsupported abstention with a cited source and confidence 0.8; base returned confidence 100 instead of 0–1. The trial is therefore **not** the default scorer.

## Implemented integration

`SCORER_MODEL_VARIANT=base` is the default. `SCORER_MODEL_VARIANT=trial` selects the pinned trial tag and verifies its exact digest/size at startup; `OLLAMA_MODEL_TAG` must agree if set. The M3 ready check uses the matching variant metadata. The scorer's existing Ollama `format` parameter receives the dimension-specific JSON Schema (`LocalResult` or `LocalGateResult`) for scoring. The score still passes `local_judgment` and `parse_score`; schema-shaped output alone is not accepted. The separate trial manifest is `config/model-qwen-step6c-trial.json`.

After a supported-evidence local scoring response fails M10 validation, M10 makes **one corrective local retry**. If both outputs are invalid and `HOSTED_FALLBACK_ENABLED=true`, M10 requests a Groq JSON Object Mode completion through the private M5 `/model-completion` endpoint. M10 has no direct Groq egress. M5 requires `WORKFLOW_SERVICE_TOKEN`, holds `Groq_API`, fixes the model to `qwen/qwen3.8-27b`, uses `reasoning_effort=none`, has a default-off `HOSTED_FALLBACK_MAX_CALLS=0` attempt budget, paces requests by 61 seconds under the observed 1,000 output-token/minute account cap, and handles `Retry-After`, 429 and daily-quota signals. It does not automatically retry. M10 validates hosted output against the same strict local scoring contract, including canonical citations and exact quotes. Invalid/unavailable hosted output yields a safe 502; no fabricated score or verdict is returned. A local transport outage returns a safe 503. Hosted model identity appears in the score; response latency and prompt/completion token usage are logged, even when the judgment fails validation.

To opt into the **trial for testing only**, set `SCORER_MODEL_VARIANT=trial` and leave `OLLAMA_MODEL_TAG` unset (or set it to `scd-step6c-q8:trial`). To enable hosted fallback, set `HOSTED_FALLBACK_ENABLED=true`, `HOSTED_FALLBACK_MAX_CALLS` to a small approved attempt budget, `Groq_API` and the same 32-character-or-longer `WORKFLOW_SERVICE_TOKEN` on M10 and M5; run the `tool-live` M5 service from `docker-compose.evidence.yml` alongside Step 5. The cap is per M5 process and resets on restart; the provider's account quota remains authoritative. No paid usage is authorized by these settings.

## Verification

Focused controlled tests: `python -m pytest -q tests/test_step6d_fallback.py tests/test_step5_ollama.py` → **25 passed**, one existing Starlette deprecation warning. They cover local success, corrective retry, validated fallback, invalid/unavailable hosted failure, trial opt-in, M5 pacing/token parsing and 429 daily-quota handling. No full application suite or repeated model benchmark ran.

Exactly one live Groq call was made through M5's provider code with a public Hacker News evidence card and synthetic student profile. It returned JSON Object Mode in 563 ms, using **798 prompt + 134 completion tokens**. The raw result is in `data/local/finetune/step6d/live_hosted_verification.json`. The response suggested score 2 but M10 **rejected** it: its 359-character reason exceeded the 240-character contract. The prompt now explicitly states the 240-character limit. No second live request was made. Thus, the M5 provider path is live verified, while a successful live end-to-end fallback judgment is **not** verified.

## Outstanding academic and deployment gates

- Finish human review and corrections of Step 6B labels; the 60 held-out examples and separate Section 10 verdict evaluation proposal are not human-approved.
- Obtain full base and fine-tuned prediction files locally and compare the same human-confirmed examples using complete M10 semantics.
- Verify a valid live hosted fallback response and the actual container-to-container path before operational deployment; the current live call was rejected by M10.
- Do not replace the base default or change M11 verdict rules until the fine-tuned model passes these checks.

## Final 6C run and Step 6D evaluation — 2026-12-06

This section supersedes the older preliminary-only comparison above. The final Kaggle notebook [scd-step6c-final-qlora](https://www.kaggle.com/code/mussaraza/scd-step6c-final-qlora) completed on Mussa's authenticated `mussaraza` account. The saved execution log ends at 3,867.2 seconds; the user-reported run duration is 3,867.8 seconds. The run used two T4 GPUs and the finalized 192/48/60 package. The recorded training configuration used 3 epochs, batch size 1, gradient accumulation 8, learning rate 0.0002, rank-16 LoRA, and 72 optimizer steps. Final training loss was 0.313831; the last recorded validation loss was 0.185820 at step 70. No validation measurement was recorded at step 72. Full settings and provenance are in [STEP6C.md](STEP6C.md).

Only the necessary outputs were downloaded from the 16.68 GB Kaggle result tree. The adapter is 119,801,528 bytes with SHA-256 `28ab227601226ea34f8ba8b5b0c4bc8f5b42fca31bd448987079a7b115fd4929`. The Q8_0 GGUF is 3,285,475,872 bytes with SHA-256 `a25cca39d64aac29846bc727ecb9c71bfcb1c893755a8cf7c5f50e0dbf373ba8`. Local files, predictions and run logs are under the gitignored `data/local/finetune/kaggle_step6c_final_output/`. Public count/checksum metadata is in `config/step6c-final-dataset-manifest.json`; evaluated metrics are in `config/step6c-final-evaluation.json`.

### Held-out comparison

Both saved prediction files contain one record for each of the same 60 held-out test examples. The user supplied an updated manual-approval sheet and reported personally approving all 60. Its 60 unique IDs and all corrected judgments match the packaged `test.jsonl`; see [STEP6C.md](STEP6C.md) for the private file checksum and attribution caveat. The existing metrics therefore stand without recalculation. The base produced parseable JSON for 59/60; the final fine-tuned model produced parseable JSON for 39/60. Strict validation of the saved raw prediction objects against the repository's `DimensionScore` schema passed for **0/60 for each model**. These notebook outputs use a different, extra-forbid-incompatible shape; therefore JSON parseability is not M10 validity.

| Measure | Existing base model | Final fine-tuned model |
| --- | ---: | ---: |
| Scored pairs / MAE | 19 / 1.7368 | 0 / not available |
| Within one score point | 52.63% (10/19) | not available |
| Parseable JSON | 59/60 (98.33%) | 39/60 (65.00%) |
| Strict M10 `DimensionScore` validity | 0/60 | 0/60 |
| Numerical outputs with valid evidence IDs | 17/19 | no numerical outputs |
| Numerical outputs with exact quotations | 16/19 | no numerical outputs |
| Abstention agreement on parseable outputs | 76.27% (45/59) | 30.77% (12/39) |
| Mean local generation latency | 13.04 s | 21.87 s |
| Per-score cost | not measured | not measured |

The 60 packaged references contain 34 numerical judgments and 26 intentional abstentions. The base emitted 19 numerical predictions, 40 null-score outputs, and one malformed output. The fine-tuned model emitted zero numerical predictions, 39 null-score outputs and 21 malformed outputs. The notebook's broad citation-validity rate counts empty citation arrays on abstentions as valid; the scored-only ID and exact-quote measures above separate real citation checks. No comparable hosted-teacher predictions were generated. The older 12-example preliminary MAEs (base 1.5/6 pairs, trial 0.6/5 pairs) used AI-proposed unconfirmed references and the 77/17 dataset, so they are not comparable with this final 60-example evaluation.

### Local integration and decision

The Q8_0 model was imported under `scd-step6c-q8:final`. Ollama reports digest `2fca9a7362812a154dfa1e6624c70482264f59083470ca6420b5f6a713a333d3`, size 3,285,476,036 bytes, Qwen2 architecture, and Q8_0 quantization. The original base and `scd-step6c-q8:trial` tags remain installed. `SCORER_MODEL_VARIANT=final` selects the final tag; `base` remains the default and all tags remain digest-pinned.

The final tag passed the adapter's local identity and JSON-schema warm-up at the Step 6F bounded profile (context 2048, output 256, concurrency 1). One focused demand/pain request then followed M10's actual one-correction validation path. The first answer proposed score 4 from one source and was rejected because that demand level requires independent evidence. Its corrected answer abstained but still set `has_support=false` while retaining source E1 and confidence 0.5; M10 rejected it. Thus model loading, constrained JSON generation and runtime bounds are verified, but the model has **not** produced an accepted M10 judgment in this check. No repeated benchmark was run.

Nisar remains the backend owner for model serving; the final-model variant and this AI-assisted change are prepared for his review. Mussa's actual contribution evidenced here is the Kaggle execution through his account, not inferred notebook authorship.

**Default recommendation:** retain the existing base scorer. The final fine-tuned model has lower JSON parseability, 21 malformed outputs, no numerical outputs, and no accepted M10 judgment in the focused path. Training completion and artifact import alone do not justify promotion. The final model is an experimental opt-in tag only.

### Unresolved release gates

- A valid live hosted-fallback response remains outstanding. No Groq or hosted inference API request was made during this task; the earlier rejected live attempt remains the only hosted record.
- The final model needs a successful controlled M10 response before any runtime selection. Its poor held-out result does not justify another training or benchmark cycle within this Step 6D task.
- The 6G worktree `output/step6-publication` exists on `stackmussa/6g-frontend-integration` and was left untouched. No matching 6G conversation was visible to message. Coordinate the final-model environment variable with Mussa before frontend integration.
- Step 6H still needs both members' integrated verification and academic acceptance; this AI-assisted report is not a human model-quality sign-off.
