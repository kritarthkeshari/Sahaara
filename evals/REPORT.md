# Eval report

Built by `evals/run.py` from the files in `evals/results/`. Numbers are never edited by hand. What they mean: [FINDINGS.md](FINDINGS.md).

## E2: reply intent

| Date (UTC) | Suite | Version | Cases | Accuracy | Macro F1 | Help recall | LLM calls | Cost (USD) | p50 latency (ms) | Results file | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-16 13:31 | intent | v1 | 121 | 0.843 | 0.844 | 0.88 | 0 | 0.000000 | n/a | `results/intent_v1_20261216T133157Z.json` | Baseline: keyword rules only, no AI |
| 2026-12-16 13:52 | intent | v2 | 121 | 0.934 | 0.938 | 1.0 | 99 | 0.009735 | 793 | `results/intent_v2_20261216T135206Z.json` | Safety net + Haiku 5.5 (intent_v2 prompt, effort low, threshold 0.70) |

## E1: prescription extraction

Field accuracy is measured on the medicines that were found. Critical errors would send a wrong reminder (see `evals/rx_scoring.py`).

| Date (UTC) | Suite | Version | Prescriptions | Medicine precision | Medicine recall | Dose acc. | Timing acc. | Frequency acc. | Strength acc. | Critical errors | As-needed read as scheduled | Fully correct | LLM calls | Cost (USD) | p50 latency (ms) | Results file | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-16 14:18 | rx | v1 | 60 | 0.994 | 1.000 | 0.703 | 0.884 | 0.968 | 1.000 | 0 | 0 | 22 | 60 | 0.040424 | 3649 | `results/rx_v1_20261216T141802Z.json` | Baseline: Haiku 5.5 vision, plain prompt rx_v1, effort medium, flag < 0.70 |
