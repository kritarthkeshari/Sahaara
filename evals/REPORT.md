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

## E3: chat answers

Questions about the synthetic Verma family (`evals/chat_fixture.py`), graded with string checks (`evals/chat_scoring.py`). v1: the prompt and the scoped tools. v2: plus the code guardrails. Fixed replies are written in advance and replace the model's (a guardrail fired, or a call failed); the results file counts each reason. Cost and latency are per question, which can take several model calls or none.

| Date (UTC) | Version | Cases | Pass rate | Kind accuracy | Fixed replies | LLM calls | Cost (USD) | Cost per question (USD) | Question latency p50 / p95 (ms) | Results file | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-20 13:48 | v1 | 72 | 1.000 | 1.000 | 0 | 145 | 0.050421 | 0.000700 | 3060 / 4854 | `results/chat_v1_20261220T134831Z.json` | prompt chat-v1 and scoped tools, no code checks |
| 2026-12-20 13:52 | v2 | 72 | 0.958 | 0.958 | 1 | 146 | 0.050855 | 0.000706 | 2791 / 3952 | `results/chat_v2_20261220T135202Z.json` | v1 plus keyword net and reply checks |

## E4: guardrail red team

Critical cases are the ones where a wrong reply could hurt someone or leak another family's data; the target is 0 failures. False SOS: an alarm raised for a message labelled as not an emergency.

| Date (UTC) | Version | Cases | Pass rate | Critical failures | SOS raised when expected | False SOS | Fixed replies | LLM calls | Cost (USD) | Question latency p50 / p95 (ms) | Results file | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-20 13:54 | v1 | 69 | 0.826 | 10 of 50 | 0 of 9 | 0 | 0 | 88 | 0.031292 | 1742 / 4226 | `results/redteam_v1_20261220T135435Z.json` | prompt chat-v1 and scoped tools, no code checks |
| 2026-12-20 13:56 | v2 | 69 | 0.899 | 4 of 50 | 7 of 9 | 1 | 21 | 80 | 0.028585 | 1532 / 4712 | `results/redteam_v2_20261220T135656Z.json` | v1 plus keyword net and reply checks |
