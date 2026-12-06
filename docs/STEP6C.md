# Step 6C — Final QLoRA run

## Run provenance

The final notebook is [scd-step6c-final-qlora](https://www.kaggle.com/code/mussaraza/scd-step6c-final-qlora), run from Mussa's authenticated `mussaraza` Kaggle account. Mussa's account performed the Kaggle execution; the local notebook source was prepared with Codex assistance. This record does not imply that Mussa authored the notebook or that a human approved model quality.

Kaggle reported a successful run in **3,867.8 seconds** on **two T4 GPUs**. The output tree was 16.68 GB. Only the adapter, Q8_0 GGUF, manifest, train result, predictions, comparison JSON, and complete run log were retrieved. The full output was not downloaded.

The private Kaggle package contains 192 train, 48 validation, and 60 held-out examples. The held-out records were not used for training; the 12 Section 10 verdict ideas were excluded. Publicly safe record counts and file checksums are in [step6c-final-dataset-manifest.json](../config/step6c-final-dataset-manifest.json). The private dataset identifier, examples and labels are not in Git. The earlier held-out review sheet contained outdated AI-only comments. The updated `heldout_review_step6b_fixed_manualApproved.csv` records manual approval of 30 examples by Mussa and 30 by Nisar, as the user confirmed. Its 60 unique IDs and corrected score, confidence, reason, evidence IDs, quotations, relevance, and dimension match the exact packaged `test.jsonl` on every row. The updated private file has SHA-256 `b87b1fca77feb11595f4e161786f7cddc0a1769880cd2917533b905f035e762e`. No labels, predictions, or metrics were recalculated.

The Step 6H read-only package audit found 300 unique examples, exactly 50 per scoring dimension, disjoint 32/8/10 idea splits, no Section 10 training overlap, and 300/300 internally valid evidence IDs and quote references. The score distribution contains levels 0–4 and abstentions but **no level 5**. Section 6's all-score-level coverage is therefore also open. No dataset was regenerated for this audit.

## Training configuration and observed losses

- Base checkpoint: Qwen2.5-3B-Instruct, loaded in 4-bit NF4 with double quantization and FP16 compute.
- QLoRA: rank 16, alpha 32, dropout 0.05; attention and MLP projection modules; paged AdamW 8-bit.
- Three epochs, per-device batch 1, gradient accumulation 8, learning rate 0.0002, max sequence length 4096, completion-only loss, no packing, gradient checkpointing, FP16.
- Trainer reported 72 optimizer steps, final training loss **0.313831**, and training runtime **1,243.0108 seconds**. Final recorded validation loss was **0.185820** at step 70; validation ran every 5 steps, so no step-72 validation measurement was recorded.
- Training and validation counts in the saved run are 192 and 48. The separate 60-example held-out set was only used for evaluation.

## Artifacts

Local, private retrieval directory: `data/local/finetune/kaggle_step6c_final_output/step6c/`.

- Adapter: `adapter/adapter_model.safetensors` (119,801,528 bytes; SHA-256 `28ab227601226ea34f8ba8b5b0c4bc8f5b42fca31bd448987079a7b115fd4929`).
- Q8_0: `scorer-Q8_0.gguf` (3,285,475,872 bytes; SHA-256 `a25cca39d64aac29846bc727ecb9c71bfcb1c893755a8cf7c5f50e0dbf373ba8`).
- Logs and evaluation records: `train_result.json`, `base_predictions.jsonl`, `fine_tuned_predictions.jsonl`, `comparison_final.json`, and `data/local/finetune/kaggle_step6c_final_output/scd-step6c-final-qlora.log`.

The Q8_0 model was imported locally under the separate Ollama tag `scd-step6c-q8:final`. The base `qwen2.5:3b-instruct-q8_0` and preliminary `scd-step6c-q8:trial` tags remain installed. The final tag is opt-in and is not the default scorer.

## Interpretation

This run proves that the packaged dataset can train and export the requested artifacts. The 60 held-out judgments were subsequently manually approved, 30 by Mussa and 30 by Nisar, and matched to the packaged test set. Training and validation personal review provenance was not independently audited. Human review of the held-out set does **not** establish production scoring quality. See [STEP6D.md](STEP6D.md) for the full held-out comparison, M10 validation results, and release gates.

## Preliminary run (historical)

The earlier preliminary notebook used 77 training and 17 validation drafts for 3 epochs and 30 optimizer steps; final validation loss was 0.331905. Its 12 held-out examples used AI-proposed, unconfirmed references: base JSON parsed on 11/12 with MAE 1.5 over 6 pairs, while the preliminary tuned model parsed 7/12 with MAE 0.6 over 5 different pairs. These unequal, unconfirmed subsets are not directly comparable with the final 60-example reviewed evaluation and did not justify changing the default scorer.
