"""Version 1 reply classifier: keyword rules only (no AI).

Three jobs:
1. **Baseline for the E2 eval.** It shows what plain rules can and can't do, which
   is the honest answer to "why does this need AI?".
2. **The emergency safety net.** `contains_emergency()` runs *before* the LLM (in
   intent v2, on Telegram and in the parent's chat), so a reply like "chakkar aa
   raha" always becomes an SOS, even if the LLM is down or wrong.
3. **Telling a question from a reply** in the parent's chat (`is_question`), so
   "maine subah ki dawai li kya?" can never mark a dose as taken.

The rules are deliberately simple and were written from general knowledge of how
people reply, not tuned to the eval cases. Tuning them to the test set would make
the baseline look better than it really is.

The first two jobs use separate lists. `HELP_PHRASES` is the baseline and stays as
written on 16 Dec 2026, so intent v1 can still be re-run as recorded. The safety
net uses `EMERGENCY_PHRASES`: the same words plus additions made from evidence,
each logged in docs/feedback-log.md with its before and after.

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

# The safety net's list (net v2, 20 Dec 2026). The E4 red team missed "I can't
# breathe properly" ("breath" doesn't match "breathe" as a whole word) and "I think
# I'm going to faint". The additions cover those and close variants, from general
# knowledge of how people describe these symptoms. Words common in ordinary
# medicine talk are left out on purpose: "blood" (blood pressure), "fall" (fall
# asleep), "slipped" (it slipped my mind), "fever". Measured by the `net` eval suite.
EMERGENCY_PHRASES = HELP_PHRASES + [
    # Breathing
    "breathe", "breathless", "choking", "sans", "dam ghut", "दम घुट",
    # Fainting and falls
    "faint", "fainted", "fainting", "pass out", "passed out", "collapsed", "had a fall",
    "behoshi", "बेहोशी", "chakar",
    # Stroke and heart
    "stroke", "paralysis", "numb", "numbness", "heart attack", "lakwa", "लकवा",
    "dil ka daura", "दिल का दौरा",
    # Bleeding
    "bleeding", "khoon beh", "khoon nikal", "खून बह", "खून निकल",
    # Seizures, vomiting, dizziness
    "seizure", "fits", "mirgi", "मिर्गी", "vomit", "vomiting", "throwing up", "dizziness",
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

# Words that make a message a question. In the parent's chat a question goes to the chat
# assistant and never marks a dose, whatever the classifier thinks it means. Getting this
# wrong the other way is safe: a real "taken" with "kya" in it stays unmarked, so the
# follow-up still comes.
QUESTION_WORDS = [
    # English
    "what", "when", "which", "how", "why", "who", "where", "did i", "do i", "should i",
    "can i", "have i", "am i", "is it",
    # Roman Hindi
    "kya", "kab", "kaun", "kaunsi", "kaunsa", "kaunse", "kon", "konsi", "konsa", "kitni",
    "kitna", "kitne", "kaise", "kyun", "kyu", "kyon", "kahan",
    # Devanagari
    "क्या", "कब", "कौन", "कितनी", "कितना", "कितने", "कैसे", "क्यों", "कहाँ", "कहां",
]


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


def contains_emergency(text: str, phrases: list[str] | None = None) -> bool:
    """The safety net: does the reply mention an emergency or feeling unwell?

    The app always uses the current list. `phrases` lets the `net` eval replay an
    older version of it (for example HELP_PHRASES, the net until 20 Dec 2026).
    """
    return _has_any(_normalise(text), EMERGENCY_PHRASES if phrases is None else phrases)


def is_question(text: str) -> bool:
    return "?" in text or _has_any(_normalise(text), QUESTION_WORDS)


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
