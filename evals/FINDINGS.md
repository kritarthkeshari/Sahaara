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

## E2 intent, v2: safety net + Claude Haiku 5.5 (16 Dec 2026)
Results: [results/intent_v2_20261216T135206Z.json](results/intent_v2_20261216T135206Z.json), the same 121 cases, run once. Prompt `intent_v2`, effort `low`, confidence threshold 0.70.

| Metric | v1 rules | v2 safety net + LLM |
|---|---|---|
| Accuracy | 0.843 | **0.934** (113 of 121) |
| Macro F1 | 0.844 | **0.938** |
| **Help recall (safety)** | 0.88 (3 missed) | **1.00 (0 missed)** |
| Help precision | 1.000 | 0.962 (1 false alarm) |
| `not_yet` recall | 0.680 | 0.920 |
| Accuracy on `negation_trap` cases | 0.333 | 1.000 |

**Cost and speed** (from the run, cross-checked against the `llm_calls` table):
- 99 LLM calls, 0 failed. The other 22 replies were caught by the safety net and needed no LLM call.
- Total cost **$0.009735** for the run, or about **$0.0001 per LLM call** (mean $0.0000983).
- 86,973 input and 2,076 output tokens. Input is mostly the system prompt (about 880 tokens per call).
- Latency **p50 793 ms, p95 1,418 ms** per call, measured from the container on a home connection.

### What changed from v1
- **All 3 emergencies the rules missed were caught by the LLM:** "jaldi call karo", "bp bahut high lag raha hai sir bhaari hai", "uth nahi pa rahi". The safety net caught the other 22.
- Negation is handled: "nahi bhooli, le li" is now `taken`, and "network nahi aa raha tha" is now `unknown`.
- Paraphrases of "later" ("khana kha ke lungi", "ek ghante me") are understood.

### Where v2 is still wrong (8 cases)
1. **7 of 8 errors are "unknown" when there was a clear answer.** Each is low confidence, so the reply goes to the earner. This fails *safe*, but it means extra work for the earner.
   - The LLM said "unknown" itself for "li", "Lelia", "10 min" and "wait". These are bare, very short replies.
   - The LLM was right but under the 0.70 threshold (confidence 0.6) for "already taken in the morning", "👍" and "Papa ne bhi le li aur maine bhi".
2. **1 false alarm:** "बेटा फोन करना" (son, please call) became `help` at confidence 0.70. The label is `unknown` because no problem is mentioned. A false alarm costs a worried phone call; a missed emergency costs far more. Still, if this happens often, the earner will start ignoring alerts.

### Honest caveats
- The cases are still synthetic and written by the developer. The real parents' replies (anonymised) are needed before claiming this holds up for them.
- One run only. LLM output can vary between runs, so small differences (1–2 cases) between versions shouldn't be over-read.
- The threshold of 0.70 was set before this run and was **not** tuned on these results. Lowering it to 0.6 would recover 3 cases here, but choosing it from the test set would overfit the test set. Revisit it with the parents' real replies (a candidate for the requirement-9 feedback loop).

## E1 prescriptions, v1: Haiku 5.5 vision, plain prompt (16 Dec 2026)
Results: [results/rx_v1_20261216T141802Z.json](results/rx_v1_20261216T141802Z.json). 60 synthetic prescriptions with 155 medicines ([data card](datasets/rx/README.md)), run once. Prompt `rx_v1` (it describes the fields but has no abbreviation guide), effort `medium`, medicines below confidence 0.70 flagged.

| Metric | v1 |
|---|---|
| Medicine precision / recall | 0.994 / **1.000**: all 155 found, 1 extra |
| **Critical errors** (would send a wrong reminder) | **0** |
| As-needed (SOS) read as scheduled | 0 of 8 |
| Strength / form / days of week accuracy | 1.000 / 1.000 / 1.000 |
| Frequency / duration accuracy | 0.968 / 0.968 |
| Timing accuracy | 0.884 |
| **Dose accuracy** | **0.703** |
| Fully correct prescriptions | 22 of 60 |
| Two patients on one page noticed | 3 of 3 |
| Medicines flagged for review | 7.7% |

**Cost and speed** (cross-checked against `llm_calls`): 60 calls, 0 failed, **$0.040424** in total, which is about **$0.00067 per prescription**. Latency **p50 3,649 ms, p95 5,183 ms**.

### What the errors are
**Every field error is a blank, not a wrong value.** Where the model was wrong, it left the field empty (null) instead of writing a different number or time.
- **Dose blank on 46 medicines**, and **timings blank on 18.** On rx-001, for example, "1-0-1" was read perfectly, but "BD" on its own got no dose and no times. The model recognises BD as twice daily, but the v1 prompt says "never guess", and it has no guide saying BD means 1 tablet at morning and night.
- Frequency blank on 5 medicines and duration blank on 5, mostly on low-quality images.
- **1 extra medicine:** a crossed-out line (rx-004) was read, but at confidence 0.4, so it's flagged for review rather than becoming a reminder. The smoke test on rx-026 showed the same behaviour: a struck-through line was included at 0.4, with a note that it's struck through.

Why this matters: blanks are safe, because no reminder can be created until the earner fills them in. But they mean extra manual work on the review screen for 38 of 60 prescriptions. Only 22 came out fully correct.

### Honest caveats
- **This is not real handwriting** (see the data card). A score of 0 critical errors here does not mean 0 on real doctors' handwriting. Real prescriptions from the pilot have to be checked separately.
- The gold label treats "BD" as 1 tablet per dose, which is the usual convention. That's a labelling rule, and it's written down in the data card.
- One run only.

### What v2 should change (to measure, not claim)
`rx_v2`, as planned in SCOPE: add standard abbreviation meanings to the prompt (OD, BD, TDS, HS, SOS/PRN, AC/PC, "1 tab" implied when no count is written). These are general medical conventions, not anything specific to this dataset. Targets:
- dose and timing accuracy up
- critical errors stay at 0
- as-needed medicines still never scheduled
