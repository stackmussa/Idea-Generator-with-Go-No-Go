# Step 6C preliminary Kaggle run

Mussa's authenticated Kaggle account (`mussaraza`) ran the preliminary Qwen2.5-3B-Instruct QLoRA experiment. [Saved version 2](https://www.kaggle.com/code/mussaraza/scd-step-6c-preliminary-qwen2-5-3b-qlora/output?scriptVersionId=378467331) may require access. Nisar owns the training pipeline. The source was prepared with Codex. Account use establishes where the run happened and does not identify an individual notebook author.

| Measure | Recorded result |
| --- | --- |
| Training and validation | 77 and 17 unverified teacher drafts |
| Optimization | 3 epochs, 30 optimizer steps |
| Final validation loss | 0.331905 |
| Preliminary comparison | 12 held-out cases with AI-proposed references |
| Parseable JSON | Base 11/12, tuned 7/12 |
| Numerical MAE | Base 1.5 on 6 pairs, tuned 0.6 on 5 pairs |

The numerical subsets differ. The errors cannot establish an improvement. Five tuned outputs were malformed. Confirm references with human reviewers, compare the same cases under the full scoring contract and address invalid outputs before considering a default change.

The adapter, predictions, merged weights and Q8_0 export remain private. The base scorer stays the default. The team reported that separate final training had started on 6 December 2026. This record covers only the preliminary run.
