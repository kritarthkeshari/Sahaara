"""Version 2 reply classifier: emergency safety net first, then Claude.

Flow for one parent reply:
  1. Safety net (keyword rules): an emergency word means `help`, straight away,
     with no LLM call. Emergencies never depend on the LLM being up or right.
  2. Otherwise Claude Haiku 5.5 classifies the reply into one intent, with a
     confidence between 0 and 1, as structured JSON.
  3. Confidence below 0.70 becomes `unknown`, so the reply is forwarded to the
     earner instead of being acted on (guardrail: low confidence is flagged).
  4. If the LLM call fails (API down, bad output), the reply also becomes
     `unknown`, and the earner sees it. Failing safe, never guessing.

The AI only *interprets* replies. What happens next (alerts, follow-ups) is
decided by fixed rules elsewhere, never by the model.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.models.llm_call import LlmPurpose
from app.services.intent_rules import contains_emergency
from app.services.llm_client import CallRecord, LlmClient

PROMPT_VERSION = "intent_v2"
CONFIDENCE_THRESHOLD = 0.70

Intent = Literal["taken", "not_yet", "refill", "help", "unknown"]

SYSTEM_PROMPT = """\
You classify WhatsApp replies from elderly parents in India to a medicine reminder.
The reminder they received said: "It's time for your medicine. Please reply after taking it."

Replies may be in Hindi (Roman script or Devanagari), English, or a mix, with typos,
missing spaces, emoji and very short answers.

Choose exactly one intent:
- taken: they have taken the dose.
- not_yet: not taken yet; will take later; forgot; busy; asleep; waiting for food.
- refill: the medicine has run out or is about to run out, or needs to be bought.
- help: they feel unwell, are in pain, fell, can't get up, feel dizzy or weak, have
  trouble breathing, or ask for urgent help or an urgent call.
- unknown: not about this dose, or too unclear to act on (greetings, questions about
  other things, a bare "ok").

If a reply contains more than one intent, use this priority: help > refill > not_yet > taken.
Read the whole reply: a negative word (nahi, not) does not always mean not_yet.

Also give your confidence from 0.0 to 1.0 that the intent is correct. Use a low
confidence when the reply is ambiguous.

Examples (not exhaustive):
- "haan beta kha liya tha" -> taken
- "abhi chai pi rahi hu, phir lungi" -> not_yet
- "goliyan bas aaj tak ki hain" -> refill
- "aankhon ke aage andhera aa raha hai" -> help
- "aaj mandir jaana hai" -> unknown
"""


class IntentOutput(BaseModel):
    """The JSON shape Claude must return (structured output)."""

    intent: Intent
    confidence: float = Field(description="0.0 to 1.0: how sure you are of the intent")


@dataclass
class IntentResult:
    intent: Intent
    # Where the answer came from: "safety_net", "llm", "llm_low_confidence", "llm_failed"
    source: str
    confidence: float | None = None
    llm_intent: str | None = None  # what the LLM said, before the threshold was applied
    call: CallRecord | None = None


_default_llm: LlmClient | None = None


def _llm() -> LlmClient:
    global _default_llm
    if _default_llm is None:
        _default_llm = LlmClient()
    return _default_llm


def classify(text: str, llm: LlmClient | None = None, related_id=None) -> IntentResult:
    # 1. Safety net: emergencies never wait for (or depend on) the LLM.
    if contains_emergency(text):
        return IntentResult(intent="help", source="safety_net")

    # 2. Ask Claude.
    parsed, call = (llm or _llm()).parse(
        purpose=LlmPurpose.intent_classify,
        prompt_version=PROMPT_VERSION,
        system=SYSTEM_PROMPT,
        user_text=f"Parent's reply:\n{text}",
        output_model=IntentOutput,
        max_tokens=1024,
        effort="low",
        related_id=related_id,
    )

    # 4. Failure: fail safe to unknown (the earner sees the reply).
    if parsed is None:
        return IntentResult(intent="unknown", source="llm_failed", call=call)

    confidence = min(max(parsed.confidence, 0.0), 1.0)  # clamp to 0..1

    # 3. Low confidence: don't act on it, flag it to the earner as unknown.
    if confidence < CONFIDENCE_THRESHOLD:
        return IntentResult(
            intent="unknown", source="llm_low_confidence", confidence=confidence,
            llm_intent=parsed.intent, call=call,
        )

    return IntentResult(
        intent=parsed.intent, source="llm", confidence=confidence,
        llm_intent=parsed.intent, call=call,
    )
