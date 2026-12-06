# Step 6A dataset preparation

The preparation pipeline produced 300 candidates from 50 synthetic software ideas and a local corpus of 1,546 cards. Each idea has six scoring dimensions. The deterministic split keeps each idea in one partition, with 192 training, 48 validation and 60 held-out candidates. Candidate generation assigns no approved scores.

## Private inputs

Keep the corpus in `data/local/cards.jsonl` and the following UTF-8 JSON inputs under `data/local/finetune/`. The public source reads these inputs separately so the idea lists, evaluation prompts and excerpts stay private. The five synthetic profile templates remain in the generator.

| Input | Format and use |
| --- | --- |
| `evidence_first_catalog.json` | 50 arrays of card ID, synthetic title and description. Use `--catalog` to supply another local path. |
| `corrected/quality_picks.json` | Six arrays of dimension, title, exact excerpt and relevance note for the optional spot check. |
| `section10_prompts.json` | Arrays of title, description and sampling stratum for initial preparation only. Verification reads the existing private proposal. |
| `legacy_ideas.json` | Arrays of title and description for the older generator only. |

The original local sources hold these inputs in the catalog file and the literals `quality_sample.PICKS`, `section10_verdict.IDEAS` and `prepare_dataset.IDEAS`. Transfer them privately as JSON if reproducing that snapshot. Keep the separate 12-idea Section 10 proposal out of training. Its approval and independent human verdicts remain open.

Generate the corrected candidates in a fresh directory with `python -m jobs.training.prepare_evidence_first --out <new-directory>`. Pass the resulting candidates file and directory to the split and validation commands using `--input` and `--out`. Verify exclusions with `python -m jobs.training.section10_verdict` against the corrected directory and private proposal.

The following older commands are retained for provenance.

```powershell
.\.venv\Scripts\python.exe jobs/training/prepare_dataset.py
.\.venv\Scripts\python.exe jobs/training/split_dataset.py
.\.venv\Scripts\python.exe jobs/training/validate_dataset.py
```

The generated records are candidates, not labels. Ideas and profiles are explicitly synthetic; profile fields follow `StudentProfileInput` (skills, hours_per_week, weeks_available, team_size, compute, goal, interests). Evidence is copied verbatim from the local M6 corpus with its canonical ID and URL. Do not interpret a candidate as a factual claim about market demand. The deterministic split reserves 10 ideas as held-out and partitions 40 ideas into training and validation; Section 10 verdict ideas may be passed as a JSON array via `--verdict-ideas` and are excluded.
