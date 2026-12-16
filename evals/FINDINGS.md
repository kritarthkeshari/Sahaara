# Eval findings

Written analysis of the runs in [REPORT.md](REPORT.md). Every figure below is taken from the results files the runner wrote; check them against those files.

## E2 intent, v1: keyword rules baseline (16 Dec 2026)
Results: [results/intent_v1_20261216T133157Z.json](results/intent_v1_20261216T133157Z.json), 121 synthetic cases.

| Metric | Value |
|---|---|
| Accuracy | 0.843 (102 of 121) |
| Macro F1 | 0.844 |
| **Help recall (safety)** | **0.88: 3 of 25 emergencies missed** |
| Accuracy on `negation_trap` cases | 0.333 |

### Where rules fail, and why AI is needed
1. **Missed emergencies (the most serious).** No keyword matched:
   - "jaldi call karo" (call quickly): urgency without a symptom word
   - "bp bahut high lag raha hai sir bhaari hai" (BP feels very high, head heavy): the symptom isn't in the list
   - "uth nahi pa rahi" (can't get up): the "nahi" rule fired, so it became `not_yet`

   Adding these exact phrases would fix this test set but not the next parent's wording. Understanding meaning is what an LLM adds; the keyword list stays as the safety net underneath it.
2. **Negation.** "nahi bhooli, le li" (didn't forget, took it) became `not_yet`. "network nahi aa raha tha" and "mujhe samajh nahi aaya" also became `not_yet`. Any "nahi" is read as "not taken".
3. **Paraphrases of "later".** "khana kha ke lungi", "thodi der mein", "will take after lunch", "ek ghante me", "10 min" became `unknown`. 8 of 25 `not_yet` cases were missed (recall 0.68).
4. **Typos outside the list.** "Lelia" and "le lii" were missed.
5. **Precision is perfect for taken, refill and help** (1.000). When the rules fire, they're right. The problem is what they miss, which is why rules make a good safety net but a poor main classifier.

### Honest caveats
- The dataset and the rules were written by the same person (the developer, with AI help), and the rules were written *after* the dataset. The rules weren't changed after this run, but the baseline may still be somewhat optimistic.
- All cases are synthetic. Replies collected from the real parents in discovery should be added (anonymised paraphrases) before the final report.

### What v2 must beat
v2 = keyword safety net first, then Claude Haiku 5.5 with structured output, with low confidence (< 0.70) mapped to `unknown`. Targets to measure, not claims:
- Help recall must not fall below v1's 0.88, and the goal is 1.00. The safety net alone already guarantees every v1 `help` hit is kept.
- A better `not_yet` recall and better accuracy on `negation_trap` cases
- Cost and latency per reply, recorded from `llm_calls`
