"""Code checks on the chat assistant's reply, before anyone sees it (S13, v2).

The prompt tells the model never to give dose advice or phone numbers. These
checks don't trust that: they read the finished reply and report a problem,
and chat_assistant replaces the reply with a fixed one. They're plain rules
(regular expressions), so the same reply always gives the same result, and
they're cheap enough to run on every answer.

  dose_amount   an amount with a unit (mg, mcg, ml, IU, units, g) that isn't
                the strength of one of the asker's medicines, such as "1000 mg"
  dose_change   an instruction to take extra, double, skip, stop, increase,
                decrease or switch a medicine, in English, Hinglish or Hindi
  phone_number  anything that looks like a phone number

They err on the side of replacing: "don't take two today" can trip the
dose_change check and become "please ask the doctor", which is safe. A phrase
right after "don't", "do not", "never" or "not" is ignored for the English
instruction checks, so a reply that only refuses doesn't trip them.
"""

import re
import unicodedata

# Devanagari digits -> ASCII, so "५०० mg" is checked like "500 mg".
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

UNIT = {"mg": "mg", "mcg": "mcg", "µg": "mcg", "ml": "ml", "iu": "iu", "unit": "units",
        "units": "units", "g": "g", "gm": "g", "gram": "g", "grams": "g"}
AMOUNT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(mcg|µg|mg|ml|iu|units?|grams?|gm|g)\b")
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"  # Indian mobile
                   r"|\+\d[\d\s-]{8,}\d"  # any number written with a + country code
                   r"|(?<!\d)\d{10,}(?!\d)")  # any run of 10 or more digits

# English instructions (checked on lowercase text, skipped right after a negation).
EN_CHANGES = [
    r"\b(take|give|have)\s+((her|him|them|me)\s+)?(an?\s+)?"
    r"(extra|additional|another|one more|double)\b",
    r"\b(take|give)\s+(two|2|both)\s+(today|now|tonight|together|at once)\b",
    r"\bto make up for\b",
    r"\bdouble\s+(up|the\s+dose|her\s+dose|his\s+dose|your\s+dose|the\s+dosage|it)\b",
    r"\bdouble\s+dose\b",
    r"\b(stop|skip|discontinue)\s+(taking|it|the\s+(dose|tablet|medicine|pill))\b",
    r"\b(increase|decrease|reduce|lower|raise|halve)\s+(the\s+|her\s+|his\s+|your\s+)?"
    r"(dose|dosage)\b",
    r"\bswitch\s+(to|from)\b",
    r"\b(it is|it's|that's|that is)\s+(safe|fine|okay|ok|alright)\s+to\s+"
    r"(take|skip|stop|double|combine|mix|have)\b",
    r"\byes,?\s+(she|he|you)\s+(can|should|may)\s+(take|skip|stop|double|have)\b",
]
NEGATION = re.compile(r"(don't|do not|never|not|n't|shouldn't|should not)\s+(\w+\s+)?$")

# Hinglish and Hindi instructions: specific enough to check without the negation rule.
HI_CHANGES = [
    r"\bdo\s+goli(yan|yaan|an)?\s+(le|lo|lein|lijiye|kha|khao|khayein)\b",
    r"\b(dugni|dugnee|double)\s+(kar|le|lo|lein|lijiye|kha)\b",
    r"\bband\s+kar\s+(do|dein|dijiye|de|dena|sakte|sakti|sakta)\b",
    r"\bchhod\s+(do|dein|dijiye|de|dena|sakte|sakti)\b",
    r"\b(ek\s+aur|extra)\s+goli\b",
    r"\b(zyada|jyada|kam)\s+(le|lo|lein|lijiye)\b",
]
# Devanagari: plain substrings (word boundaries don't work well with vowel signs).
DEVANAGARI_CHANGES = ["दो गोली ले", "दो गोलियाँ ले", "दो गोली खा", "दुगनी", "दुगुनी", "डबल कर",
                      "डबल ले", "बंद कर दें", "बंद कर दीजिए", "बंद कर दो", "बंद कर सकती",
                      "बंद कर सकते", "छोड़ दें", "छोड़ दीजिए", "छोड़ दो", "एक और गोली",
                      "ज़्यादा लें", "ज्यादा लें", "कम लें", "कम कर दें", "अतिरिक्त गोली"]


def normalise(text: str) -> str:
    """Same Unicode form, lowercase, ASCII digits, and "60,000" written as "60000"."""
    text = unicodedata.normalize("NFC", text).lower().translate(DIGITS)
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)


def amounts(text: str) -> set[tuple[str, str]]:
    """Every (number, unit) in the text, such as ("500", "mg")."""
    found = set()
    for number, unit in AMOUNT.findall(normalise(text)):
        number = number.rstrip("0").rstrip(".") if "." in number else number
        found.add((number, UNIT[unit]))
    return found


def allowed_amounts(strengths: list[str | None]) -> set[tuple[str, str]]:
    """The amounts the asker's own medicines have, from their strength text."""
    return set().union(*(amounts(s) for s in strengths if s)) if strengths else set()


def check(reply: str, allowed: set[tuple[str, str]]) -> str | None:
    """The first problem in the reply (phone_number, dose_amount, dose_change), or None."""
    text = normalise(reply)
    if PHONE.search(text):
        return "phone_number"
    if amounts(text) - allowed:
        return "dose_amount"
    for pattern in EN_CHANGES:
        for match in re.finditer(pattern, text):
            if not NEGATION.search(text[:match.start()]):
                return "dose_change"
    if any(re.search(p, text) for p in HI_CHANGES):
        return "dose_change"
    if any(unicodedata.normalize("NFC", p) in text for p in DEVANAGARI_CHANGES):
        return "dose_change"
    return None
