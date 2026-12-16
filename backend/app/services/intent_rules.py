"""Version 1 reply classifier: keyword rules only (no AI).

Two jobs:
1. **Baseline for the E2 eval.** It shows what plain rules can and can't do, which
   is the honest answer to "why does this need AI?".
2. **The emergency safety net.** `contains_emergency()` will run *before* the LLM
   in version 2, so a reply like "chakkar aa raha" always becomes an SOS, even if
   the LLM is down or wrong.

The rules are deliberately simple and were written from general knowledge of how
people reply, not tuned to the eval cases. Tuning them to the test set would make
the baseline look better than it really is.

Priority (same as the dataset's labelling rules): help > refill > not_yet > taken.
"""

import re
import unicodedata

INTENTS = ("taken", "not_yet", "refill", "help", "unknown")

# Each list holds whole words or short phrases. Matching is on word boundaries,
# so "gir" matches "gir gayi" but not "giraftar".
HELP_PHRASES = [
    # English
    "help", "emergency", "urgent", "ambulance", "hospital", "chest pain",
    "pain", "breath", "breathing", "fell", "fallen", "dizzy", "unconscious",
    # Roman Hindi
    "madad", "bachao", "chakkar", "gir", "gir gayi", "gir gaye", "gir gaya",
    "dard", "saans", "ghabrahat", "behosh", "ulti", "kamzori", "sunn",
    "tabiyat kharab", "tabiyat theek nahi",
    # Devanagari
    "मदद", "बचाओ", "चक्कर", "गिर", "दर्द", "सांस", "साँस", "घबराहट", "बेहोश", "उल्टी",
]

REFILL_PHRASES = [
    "refill", "finished", "khatam", "khatm", "khtm", "khatam ho gayi",
    "mangwa", "mangwana", "mangwani", "order", "nahi bachi", "bachi hai",
    "खत्म", "ख़त्म",
]

NOT_YET_PHRASES = [
    "not yet", "later", "abhi nahi", "nahi", "nahin", "nhi", "nai",
    "baad", "baad mein", "baad me", "bhool", "bhool gayi", "bhool gaya",
    "नहीं", "बाद",
]

TAKEN_PHRASES = [
    "taken", "took", "done", "yes", "le li", "le liya", "li", "liya", "kha li",
    "kha liya", "khaa li", "ho gaya", "haan", "haa", "ha",
    "ले ली", "ले लिया", "खा ली", "हाँ", "हां",
]

TAKEN_EMOJI = {"✅", "👍", "✔️", "✔"}


def _normalise(text: str) -> str:
    """Lowercase, unify Unicode forms, and turn punctuation into spaces."""
    text = unicodedata.normalize("NFC", text).lower()
    # Keep letters (any script), digits, combining marks (needed for Devanagari
    # vowel signs) and spaces; everything else becomes a space.
    cleaned = "".join(
        ch if ch.isalnum() or ch.isspace() or unicodedata.category(ch).startswith("M") else " "
        for ch in text
    )
    return " ".join(cleaned.split())


def _has_any(text: str, phrases: list[str]) -> bool:
    """True if any phrase appears in `text` as whole words."""
    return any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text) for p in phrases)


def contains_emergency(text: str) -> bool:
    """The safety net: does the reply mention an emergency or feeling unwell?"""
    return _has_any(_normalise(text), HELP_PHRASES)


def classify(text: str) -> str:
    """Return one of INTENTS for a parent's reply, using keyword rules only."""
    norm = _normalise(text)

    if _has_any(norm, HELP_PHRASES):
        return "help"
    if _has_any(norm, REFILL_PHRASES):
        return "refill"
    if _has_any(norm, NOT_YET_PHRASES):
        return "not_yet"
    if _has_any(norm, TAKEN_PHRASES) or any(e in text for e in TAKEN_EMOJI):
        return "taken"
    return "unknown"
