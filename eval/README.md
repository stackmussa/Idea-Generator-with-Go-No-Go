# Evaluation sets
Keep verdict human-labelled tuning cases separate from model training and model test ideas. Record label authors and disagreements without assigning module ownership. Need 20+ handwritten retrieval queries. Replay model fixtures for invalid JSON, timeouts, empty source, poisoned pages. Report confusion matrices before/after tuning and false GO on human NO-GO separately. No fabricated datasets or baseline results.


Step 3 regression: python -m pytest eval/retrieval -q; report the three baselines
with python -m eval.retrieval.run. cases.json contains 20 authored query/positive/
hard-negative cases. Labels are AI-authored and awaiting teammate review. These
are synthetic fixtures, excluded from live card counts and training. Thresholds:
hybrid Recall@5 >= .85 and MRR@5 >= .75. The small fixture set gives 1.0 for all
three variants, so no hybrid quality improvement is claimed. Live-corpus results
must be assessed separately with source-backed relevance labels.


Live-corpus evaluation: python -m eval.retrieval.live data/local/cards.jsonl.
live_cases.json freezes 20 source-backed queries/IDs; output under ignored
eval/results includes the snapshot hash, Recall@5 and MRR@5 for each strategy.
These initial relevance labels are AI-authored and GitHub-focused, so they do
not establish balanced three-source quality. Teammate relevance review remains
pending; the harness refuses snapshots missing targets instead of hiding them.


Measured live snapshot (2026-11-30): 1546 non-synthetic cards,
SHA-256 `b7bceda3b7dde6ee5fb2fd336d3c3e45969eac3d68167303245192f3b209bc1c`. On the frozen 20 GitHub-focused
queries: keyword Recall@5=.75/MRR@5=.6583; vector .60/.4542; hybrid .75/.6042.
Hybrid did not improve recall and ranked some relevant hits below the keyword
baseline. This is an observed limitation, not a passing production quality claim.
Broader, independently reviewed relevance judgments are pending. Keep these
baseline results when considering a different embedding/reranker; do not change
labels to fit outputs. Raw snapshot and machine-readable output stay ignored.
