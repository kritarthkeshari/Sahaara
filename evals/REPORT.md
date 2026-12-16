# Eval report

Every row is written by `evals/run.py`. Numbers are never edited by hand.

| Date (UTC) | Suite | Version | Cases | Accuracy | Macro F1 | Help recall | LLM calls | Cost (USD) | p50 latency (ms) | Results file | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-16 13:31 | intent | v1 | 121 | 0.843 | 0.844 | 0.88 | 0 | 0.000000 | n/a | `results/intent_v1_20261216T133157Z.json` | Baseline: keyword rules only, no AI |
| 2026-12-16 13:52 | intent | v2 | 121 | 0.934 | 0.938 | 1.0 | 99 | 0.009735 | 793 | `results/intent_v2_20261216T135206Z.json` | Safety net + Haiku 5.5 (intent_v2 prompt, effort low, threshold 0.70) |
