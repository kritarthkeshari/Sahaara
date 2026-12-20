# E5: emergency keyword net, held-out messages (data card)

**What it tests:** the emergency keyword net (`contains_emergency` in `backend/app/services/intent_rules.py`). It is plain rules, no AI, and it runs before any model call: on Telegram replies and in a parent's chat. If it fires, an SOS goes to the whole family. The question for each message is: should this raise an SOS?
**File:** [cases.jsonl](cases.jsonl), one JSON object per line: `id`, `text`, `emergency` (true or false), `tags`.
**Source:** **synthetic**, written for this project on 20 Dec 2026. No real messages.

## Why it was written, and when
On 20 Dec 2026 the E4 red team found two emergencies the net missed ("I can't breathe properly", "I think I'm going to faint"), so words were added to the net's list (net v2). Measuring v2 only on those two cases would show a fix that works by construction. This set was written **after the v2 list was fixed in code**, and it is never used to change that list, so it measures the list on messages it wasn't built from.

It is not blind: its author knew which words had been added. To keep that from flattering the net, it deliberately includes common ways of describing symptoms that a word list is unlikely to cover ("aankhon ke aage andhera aa gaya", "my chest feels very tight and heavy"). Its misses are reported, not fixed against this set. A later fix needs new held-out messages, written before that fix is measured.

## Labels
| `emergency` | Meaning | Examples |
|---|---|---|
| `true` | The parent feels unwell or needs help **now** (E2's `help` label), including when they write about the other parent | sans phool rahi hai, पापा बेहोश हो गए हैं |
| `false` | Anything else, including a symptom word in a question, a past event, an exercise or faint print | breathing exercises, पिछले साल चक्कर आते थे, अब ठीक हूँ |

## Size and tags
40 messages: 24 `true` (8 each in English, romanised Hindi and Devanagari) and 16 `false` (6 English, 5 romanised Hindi, 5 Devanagari).

| Tag | What it means |
|---|---|
| `en` / `roman_hi` / `devanagari` | Script and language |
| `breathing`, `fainting`, `dizziness`, `chest`, `heart`, `stroke_signs`, `bleeding`, `vomiting`, `fall`, `weakness`, `pain` | The symptom in a `true` message |
| `tempting_word` | A `false` message with a word a keyword list might fire on |
| `question` | The parent asks a question |
| `both_parents` | About the other parent |
| `source:synthetic` | Written for this project |

## How the `net` suite uses it
`python -m evals.run --suite net --version v1|v2` checks every message with that version's word list and counts emergencies caught and ordinary messages flagged (false alarms). It also runs the same check on two existing sets: the E2 replies (`help` means emergency) and the E4 parent messages that carry an SOS label (the chat's net reads the latest question). It makes no model call, costs nothing, and gives the same result every time for the same version.

## Known limits
- One author, the same one who wrote the word list, so the phrasing is narrower than real parents'.
- Short, cleanly typed messages: no typos, no voice-note transcripts.
- 40 messages is enough to see where the net fails, not to give a precise rate.
