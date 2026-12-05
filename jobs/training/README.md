# Step 6A and 6B dataset pipeline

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


## Step 6B labelling and review

The project reports the pipeline complete. The pilot and checkpoint notes below describe earlier runs. Human confirmation, conflict resolution and final evaluation are separate gates. Keep all local checkpoints, drafts, corrections and exports private. The two Step 6B test modules use those private files and cannot pass in a fresh checkout without fixtures.

The optional AI proposal generator reads `corrected/ai_proposal_inputs.json` inside the private directory. This is the original local `ai_review_heldout.PROPOSALS` mapping serialized as JSON, keyed by idea title and then dimension. Each value contains score, confidence, exact quote and reason. These proposals require independent human review.

Optional draft labels require a compatible hosted chat-completions endpoint, authorization to incur usage, and `LABEL_API_URL`, `LABEL_MODEL`, `LABEL_API_KEY`. Draft labels require human correction and verification. The approved exporter refuses any record not marked `human_verified`; approved output uses conversational `messages` JSONL. Review `human_review.csv`; record reviewer identity and citation/quotation checks. Keep verdict evaluation records outside this directory and training split.

## Groq teacher and historical pilots

Set `LABEL_API_URL=https://api.groq.com/openai/v1/chat/completions`, `LABEL_MODEL=qwen/qwen3.8-27b`, and `LABEL_API_KEY` in the same PowerShell process that launches Python. Do not print the key. Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m jobs.training.label_dataset --check-model
.\.venv\Scripts\python.exe -m jobs.training.label_dataset --pilot
```

The pilot selects one candidate per dimension. It appends validated draft labels to `draft_labels.jsonl`, failures to `rejected_labels.jsonl`, and skips completed IDs on resume. A rejected candidate remains unapproved. Model availability is checked against the account's `/models` endpoint. If that endpoint alone returns 403, the pilot uses the exact requested model in chat completion to verify access; it never substitutes a model. A 400, 401, 403, or 404 from chat completion stops immediately with a sanitized Groq error. The first pilot request returned Groq `json_validate_failed` under strict JSON schema mode; the script now requests Groq JSON Object Mode with explicit JSON instructions and applies the Pydantic M10 contract, exact quote, and evidence ID checks locally. Semantic relevance is also requested from the teacher and must be checked by humans. Source text is treated as untrusted data. Features and hard gate facts are kept empty pending separate verification.

If both model-list and chat-completion return 403, stop. Check the Groq Console organization and project model permissions and confirm the key belongs to the intended project. The script reports the provider's error code when JSON is returned; for a non-JSON 403 it reports content type, server and request ID to distinguish an upstream gateway response. Do not repeatedly rerun the pilot until the permission or gateway issue is resolved.

The three rubric-correction responses are stored separately in `corrected/rubric_retest_*.jsonl`. Differentiation is plausible; Competition and Feasibility still fail semantic rubric review in `rubric_retest_quality_review.json`. Their earlier drafts and all raw responses remain preserved. The local replay command checks both generations of saved Competition and Feasibility responses and appends invalid judgments to `rubric_quarantine.jsonl` without erasing their historical drafts:

```powershell
.\.venv\Scripts\python.exe -m jobs.training.replay_rubric_quality
```

The completed representative batch used:

```powershell
.\.venv\Scripts\python.exe -m jobs.training.representative_batch --run
```

The plan at `corrected/representative_18_plan.json` fixes 18 distinct train/validation ideas, three candidates per dimension. It includes supported evidence and available insufficient-evidence cases. The runner sends at most one request per planned example, uses the existing model, JSON Object Mode, rate limiter, and `.env` `Groq_API` key, and checkpoints every attempt and raw response. Re-running the command skips attempted IDs and recovers any saved but unvalidated response locally. Invalid judgments go to `representative_18_quarantine.jsonl`; the runner continues with the other candidates. HTTP 429 or a transport failure stops the batch without retry. No model call is used for validation. Competition and Feasibility numerical judgments must include supporting facts and named rubric conditions in their response; Feasibility also supplies a profile check. A quarantined judgment requires human correction or evidence-backed abstention, never an invented replacement score.

The corrected teacher contract requires the eight M10 judgment fields for every dimension. Only numerical Competition and Feasibility responses also require structured supporting facts and named rubric conditions; Feasibility additionally requires a profile check. Both supported and abstention JSON examples are invented format illustrations, and the prompt forbids copying them. The requested completion allowance is 1,024 tokens, capped at 1,000 for this account because a saved Groq 429 reported an output-token-per-minute limit of 1,000; the response header's 8,000-token limit is a separate limit. The existing header-based pacing and stop-on-429 behavior remain.

To revalidate the 18 saved responses without a hosted request, run:

```powershell
.\.venv\Scripts\python.exe -m jobs.training.replay_representative
```

This writes separate `representative_18_replay_*` files and preserves every raw response and historical decision. For Demand/Pain, Differentiation, Risk and Learning, replay ignores only the three nonapplicable audit fields if present; it records those ignored field names per example. It never supplies a missing score, M10 field, citation, quote, rubric condition or profile value. The completed local replay recovered seven numerical **drafts**, confirmed four abstentions with no supplied evidence, flagged two evidence-bearing copy-like abstentions for human review, and left five incomplete responses quarantined. None of these records is human verified.

Final Step 6B verification used exactly those five unresolved candidates with `--verify-five`. The separate `corrected/final5_*` checkpoints contain five raw responses and five locally valid drafts, with no retries or new quarantines. Earlier responses and decisions remain unchanged. The 20-row `corrected/step6b_human_correction.csv` includes all representative candidates plus the two unresolved older pilot labels; its correction, citation, quotation and reviewer fields are blank. It records prior rejection reasons and flags questionable abstentions and score rationales. This is a human correction package, not an approved training export.

After reviewing the bounded verification, the standalone resumable command for the remaining corrected candidates is:

```powershell
.\.venv\Scripts\python.exe -m jobs.training.label_dataset --full
```

Run from the repository root with `Groq_API` in `.env`. The full runner processes held-out examples first, then training and validation examples. It uses the same model, JSON Object Mode prompt, strict local M10/rubric checks and saved rate state. It skips every previously attempted pilot and representative candidate, checkpoints requests and raw responses, recovers saved responses locally on resume, quarantines individual invalid labels without retry, and stops on HTTP 429. Human correction and the separate Section 10 verdict evaluation approval remain pending before training.

The full-run labeller uses the same prompt and local checks and quarantines individual failures while continuing other candidates. It retains the existing rate limiter, raw-response checkpoints, and resume behavior. The earlier interrupted full run used the previous candidate set and is preserved for provenance. Neither runner changes the 192/48/60 partition files. To regenerate the held-out review form from non-quarantined drafts, run:

```powershell
.\.venv\Scripts\python.exe -m jobs.training.review_dataset --base data/local/finetune/corrected
```

The 60 held-out rows assign 30 to Mussa and 30 to Nisar. Assignments are not reviews. Reviewers must inspect idea relevance, exact quotations, citations, score, and confidence, then enter their identity, corrections, comments, and status. The review generator preserves entered review fields and completed rows when refreshed. Keep the separate Section 10 verdict evaluation ideas outside training. Export requires explicit human verification and an approved review status; no unlabelled, draft, or rejected row is exported.

## Held-out evaluation review

The Excel-friendly `data/local/finetune/corrected/heldout_review_step6b.csv` has 60 examples, with rubric anchors, synthetic profiles, evidence excerpts and links, latest hosted judgments, and editable review fields. `NO_HOSTED_DRAFT` and `QUARANTINED_NO_VALID_DRAFT` require a complete human judgment. Mussa and Nisar each have 30 assigned rows. After hosted labelling, run `python -m jobs.training.heldout_review` to refresh pending rows with new drafts. It preserves entered review fields and keeps completed rows unchanged.

Reviewers enter `reviewer_name` and `review_status=approved`, check `evidence_validity` (`valid` or `insufficient`), and set `citation_validity` and `quotation_accuracy` to `valid` for numerical scores or `not_applicable` for abstentions. For a usable hosted draft, blank correction fields accept its values; score changes require `corrected_reason`. For a missing or quarantined draft, enter all corrected fields: score `0`–`5` or `abstain`, confidence, reason, evidence IDs and quotes as JSON arrays, evidence relevance (`true` or `false`), and relevance reason. Abstentions have confidence `0` and empty evidence IDs and quotations. No review status is pre-approved.

After all 60 rows are approved, run `python -m jobs.training.heldout_review --import-completed`. It validates the M10 structure, canonical evidence IDs, exact quote substrings, review checks, held-out split, and Section 10 exclusion before writing `data/local/finetune/corrected/final/test.jsonl`. It refuses partial review or an existing output file. This evaluation file is separate from training.

## Step 6C preliminary notebook

`package_kaggle.py` prepares private inputs. Keep the resulting directory outside Git. The versioned `kaggle_step6c_preliminary.ipynb` contains source only. Its paired cell source uses IPython syntax including `%pip`. The builder converts that source to notebook JSON. The final training session is managed separately.
