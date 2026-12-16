"""Prescription photo -> structured medicine list (Claude Haiku 5.5, vision).

What it does:
  - sends the image to Claude with a JSON schema (structured output), so the
    reply is always a valid `RxExtraction`
  - each medicine carries a confidence; anything below 0.70 is flagged for the
    earner's review screen
  - if the call fails, it returns None and the prescription is marked `failed`
    (the earner adds the medicines by hand instead)

Why AI: prescriptions mix handwriting, abbreviations (OD, BD, 1-0-1, SOS), Hindi
and messy photos. No fixed rule set can read them reliably.

Guardrail: nothing extracted here reaches the parent. The earner reviews,
edits and approves the list first; only then are reminders created.
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.models.llm_call import LlmPurpose
from app.services.llm_client import CallRecord, LlmClient

PROMPT_VERSION = "rx_v1"
CONFIDENCE_THRESHOLD = 0.70  # below this, the field is highlighted for review

Form = Literal["tablet", "capsule", "syrup", "gel", "cream", "drops", "sachet", "injection",
               "inhaler", "other"]
Slot = Literal["morning", "afternoon", "night"]
Weekday = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

SYSTEM_PROMPT = """\
You read photos of Indian doctor prescriptions and pharmacy bills, and list the
medicines on them as structured data for a medicine-reminder app.

For each medicine that is prescribed, give:
- name: the medicine name as written (without "Tab"/"Cap" prefixes)
- strength: for example "500 mg", "75 mcg", "1%"; null if not written
- form: tablet, capsule, syrup, gel, cream, drops, sachet, injection, inhaler or other
- units_per_dose: how many tablets/capsules/drops per dose, for example 1 or 0.5;
  null if not written or not applicable (for example a gel)
- frequency: "daily", "weekly" or "as_needed"; null if the page doesn't say
- timings: the times of day to take it, using only "morning", "afternoon", "night";
  empty if not stated or if the medicine is taken only when needed
- days_of_week: for weekly medicines, the day(s); otherwise empty
- duration_days: how many days to take it; null if not stated
- instructions: other directions as written (for example "after food"); null if none
- confidence: 0.0 to 1.0, how sure you are that this medicine's details are right

Also report:
- multiple_patients: true if the page has prescriptions for more than one patient
- unreadable_parts: short notes on anything you couldn't read

Only include what is written on the page. Never guess a dose or a time that isn't
written: leave it null or empty and lower the confidence.
"""


class ExtractedMedicine(BaseModel):
    name: str
    strength: str | None
    form: Form | None
    units_per_dose: float | None
    frequency: Literal["daily", "weekly", "as_needed"] | None
    timings: list[Slot]
    days_of_week: list[Weekday]
    duration_days: int | None
    instructions: str | None
    confidence: float = Field(description="0.0 to 1.0")


class RxExtraction(BaseModel):
    """The JSON shape Claude must return (structured output)."""

    medicines: list[ExtractedMedicine]
    multiple_patients: bool
    unreadable_parts: list[str]


def needs_review(medicine: ExtractedMedicine) -> bool:
    """Low confidence: highlight this medicine on the earner's review screen."""
    return medicine.confidence < CONFIDENCE_THRESHOLD


_default_llm: LlmClient | None = None


def _llm() -> LlmClient:
    global _default_llm
    if _default_llm is None:
        _default_llm = LlmClient()
    return _default_llm


def extract(
    image: bytes, media_type: str, llm: LlmClient | None = None, related_id=None
) -> tuple[RxExtraction | None, CallRecord]:
    """Read one prescription image. Returns (extraction or None on failure, call record)."""
    parsed, call = (llm or _llm()).parse(
        purpose=LlmPurpose.rx_extract,
        prompt_version=PROMPT_VERSION,
        system=SYSTEM_PROMPT,
        user_text="List the medicines on this prescription.",
        output_model=RxExtraction,
        max_tokens=8000,  # room for adaptive thinking plus the JSON
        effort="medium",
        related_id=related_id,
        image=(image, media_type),
    )
    if parsed is not None:
        for med in parsed.medicines:
            med.confidence = min(max(med.confidence, 0.0), 1.0)  # clamp to 0..1
    return parsed, call
