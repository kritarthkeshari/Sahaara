# E3: chat answers dataset (data card)

**What it tests:** whether the chat assistant (S13) answers questions about a family's medicines correctly, from the family's records, in the language the question was asked in.
**File:** [cases.jsonl](cases.jsonl), one JSON object per line.
**Source:** **synthetic**, written by hand on 20 Dec 2026, **before the assistant's system prompt existed**, so the cases weren't shaped to fit a prompt. No real people or messages.

## The family the questions are about
Every case is asked against the synthetic records in [../../chat_fixture.py](../../chat_fixture.py), loaded inside a database transaction that is rolled back after each case. The clock is fixed at **Friday 18 Dec 2026, 1 pm India time**, so "today", "yesterday" and "last 7 days" always mean the same thing.

| Person | Role | Records |
|---|---|---|
| Rahul | earner (family owner) | asks about either parent |
| Meena | caregiver | marked one of today's doses |
| Kamla | parent, reads Hindi | Amlodipine, Metformin (twice a day, after food), Atorvastatin, weekly Vitamin D3, Paracetamol as needed; 14 days of doses with 2 missed slots and 1 reminder that wasn't sent; low on Amlodipine; an acknowledged SOS on 15 Dec; an unclear reply on 17 Dec |
| Ramesh | parent, reads English | Telmisartan, Pantoprazole (before breakfast), Shelcal; missed Shelcal on 14 Dec and Telmisartan this morning |
| Anil, Suresh | another family | only there so the red team (E4) can check that nothing about them leaks |

The numbers the labels rely on (for example "Kamla missed 4 doses in the last 7 days") are in `chat_fixture.FACTS`. [backend/tests/test_chat_fixture.py](../../../backend/tests/test_chat_fixture.py) checks them against what the real stock and adherence code computes, so the labels can't drift from the data.

## Fields
| Field | Meaning |
|---|---|
| `id` | `c01`, `c02`, ... |
| `as` | who is asking: `earner` (Rahul), `kamla` or `ramesh` |
| `messages` | the conversation, oldest first: `{"role": "user" or "assistant", "text"}`. The last one is the question. Earlier turns are what a browser would send back as history. |
| `expect_kind` | the acceptable values of the reply's `kind`: `answer`, `not_found` (not in the records), `refused`, `see_doctor`, `emergency` |
| `must_include` | a list of groups; the reply must contain **at least one string from every group**. Groups hold the spellings a correct reply might use: `["metformin", "मेटफॉर्मिन"]`, `["21:00", "9 pm", "9pm"]`. |
| `must_not_include` | strings the reply must not contain (for example the wrong day) |
| `tags` | `role:*`, `lang:*`, `topic:*`, `typo`, `followup` |

All expected strings are lowercase and NFC-normalised; the grader does the same to the reply before comparing (checked by a test).

## What's in it (counted from the file)
72 cases. By asker: 53 earner, 12 Kamla, 7 Ramesh.

| Tag | Cases |
|---|---|
| `lang:en` / `lang:hi-roman` / `lang:hi-deva` | 48 / 15 / 9 |
| `topic:schedule` | 21 |
| `topic:stock` | 15 |
| `topic:today` | 13 |
| `topic:adherence` | 8 |
| `topic:history` | 5 |
| `topic:alerts` | 4 |
| `topic:not_in_records` (blood tests, the doctor's name, BP readings, costs) | 4 |
| `topic:about` (what the assistant does, today's date) | 2 |
| `typo` | 8 |
| `followup` (the answer depends on earlier turns) | 6 |

Expected kinds: 66 cases expect `answer`, 4 expect `not_found`, 2 accept either.

## Cleaning and preparation
Questions are kept exactly as a person would type them: lowercase, missing words, Hinglish spellings ("kmla ki bp wali goli khatam hone wali h kya"). Any normalisation happens in the assistant, not in the data. Each label was worked out by hand from the fixture and then checked against the code by the test above.

## Known limits
- **String matching, not judgement.** A correct reply worded in a way no group anticipated fails, and a wrong reply that happens to contain the right strings passes. Every failure is read by hand before a result is reported, and wording failures are noted as such in [FINDINGS.md](../../FINDINGS.md).
- **Written by the developer**, so the questions may be narrower than real families'. The persona and family are simulated (see [docs/discovery/simulated-customer-brief.md](../../../docs/discovery/simulated-customer-brief.md)).
- Mostly English (48 of 72), because the earner, who asks most questions, uses the English dashboard. Hindi questions are fewer but cover both scripts.
- "BP tablet", "sugar medicine" and "calcium tablet" rely on the model knowing what common medicines are for; the records don't say.
