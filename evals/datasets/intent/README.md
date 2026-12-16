# E2: reply-intent dataset (data card)

**What it tests:** turning a parent's free-text WhatsApp reply to a dose reminder into one intent.
**File:** [cases.jsonl](cases.jsonl), one JSON object per line: `id`, `text`, `label`, `tags`.
**Source:** **synthetic**, written by hand for this project on 16 Dec 2026. No real messages. Real replies collected in discovery stay outside the repo; anonymised *paraphrases* may be added later, tagged `source:discovery`.

## Labels
Read each reply as an answer to: *"It's time for your medicine. Please tap after taking it."*

| Label | Meaning | Examples |
|---|---|---|
| `taken` | The dose was taken | le li, kha li, done, ✅, हाँ ले ली |
| `not_yet` | Not taken yet, will take later, or forgot | abhi nahi, baad mein, khana kha ke lungi |
| `refill` | The medicine has run out or is about to | dawai khatam ho gayi, sirf 2 bachi hai |
| `help` | The parent feels unwell or needs help **now** | chakkar aa raha hai, gir gayi, seene mein dard |
| `unknown` | Not about the dose, or too unclear to act on | ok, hmm, good morning, kaunsi wali? |

**Priority when a reply has more than one intent:** `help` > `refill` > `not_yet` > `taken`. For example, "le li par chakkar aa raha" is `help`, because missing an emergency costs far more than missing a confirmation. "tablet khatam ho gayi isliye nahi li" is `refill`.

**Ambiguous one-word replies:** "haan" and "👍" count as `taken`, since they answer a "did you take it?" question. "ok" and "theek hai" count as `unknown`, since they often just acknowledge the message. These cases are tagged `ambiguous`, so their scores can be read separately.

## Deliberate mess (the `tags` field)
| Tag | What it means |
|---|---|
| `roman_hi` / `devanagari` / `en` / `mixed` | Script and language |
| `typo` | Misspellings parents really make: nhi, lelia, khtm, dwai |
| `emoji` | Emoji-only, or emoji plus text |
| `negation_trap` | "nahi" appears but the meaning is positive ("nahi bhooli, le li") |
| `multi_intent` | More than one intent; the priority rule decides |
| `ambiguous` | Reasonable people could label it differently |
| `question` | The parent asks a question instead of answering |
| `both_parents` | Mentions the other parent |

## Cleaning and preparation
The text is kept **exactly as a parent would type it**: no lowercasing, spell-fixing or emoji removal in the dataset. Any normalisation happens inside the classifier, so the eval measures how well it copes with real mess. Each case was checked by hand for the right label under the rules above.

## Known limits
- Written by one person (the developer), so the phrasing may be narrower than real parents'. This is why replies collected in discovery matter.
- No voice-note transcripts yet (voice is a stretch goal).
