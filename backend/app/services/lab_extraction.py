"""Lab report photo -> the tracked test values on it (Claude Haiku 5.5, vision).

What it does:
  - sends the photo to Claude with a JSON schema (structured output), so the
    reply is always a valid `LabExtraction`, and a test can only be one of the
    17 tracked keys in app/services/lab_tests.py
  - then the code checks what it can (`tidy`): confidences are kept within
    0..1, a sample date that isn't a real date becomes null, and values from a
    page the model itself says isn't a lab report are dropped
  - review flags come from lab_tests.review_flags (the model was unsure, the
    value can't be real, or the same test was read twice)
  - if the call fails, it returns None and the report is marked `failed` (the
    earner types the values in instead)

Why AI: every lab prints its own layout, its own name for the same test, and
rows that look like tests but aren't. Rules would need a template per lab.

Guardrail: nothing read here reaches a chart. The earner checks, edits and
approves the values first; only approval creates lab_results rows.
"""

from datetime import date

from pydantic import BaseModel, Field

from app.models.llm_call import LlmPurpose
from app.services.lab_tests import TestKey
from app.services.llm_client import CallRecord, LlmClient

PROMPT_VERSION = "lab_v1"

SYSTEM_PROMPT = """\
You read photos of Indian medical lab reports and copy the results of a fixed
list of tests, as structured data for a family health app. A person checks
everything you return against the paper before anything is saved.

First decide is_lab_report: true only for a laboratory test report (a table of
test results). A prescription, a pharmacy bill, a discharge summary, an ECG or
a scan report is not a lab report, even if it mentions a test value: return
is_lab_report false and no results.

The tracked tests. Use exactly these keys; no other test is recorded:
- hba1c: HbA1c (glycated or glycosylated haemoglobin), the % value only
- glucose_fasting: fasting blood or plasma sugar (FBS)
- glucose_pp: blood or plasma sugar after a meal (PP, PPBS, 2 hr)
- glucose_random: random blood sugar (RBS)
- cholesterol_total: total cholesterol
- ldl: LDL cholesterol
- hdl: HDL cholesterol
- triglycerides: triglycerides
- creatinine: creatinine
- urea: blood urea or serum urea
- uric_acid: uric acid
- tsh: TSH (thyroid stimulating hormone)
- hemoglobin: haemoglobin (Hb)
- vitamin_d: 25-hydroxy vitamin D
- vitamin_b12: vitamin B12
- sodium: sodium
- potassium: potassium

For each tracked test on the report, give:
- test: its key
- name_on_report: the test name as printed
- value: the result as printed, as a number. If the result isn't a plain
  number (for example "< 8.0", "> 2000" or "Nil"), use null.
- unit: the unit as printed (for example "mg/dL", "mmol/L", "µIU/mL"); null if
  none is printed. Never convert a value or a unit.
- ref_low and ref_high: the lab's normal range as printed. "70 - 100" gives 70
  and 100; "< 200" gives only ref_high 200; "> 40" or ">= 40" gives only
  ref_low 40. If the range is printed as tiers (for example "Desirable: < 200,
  Borderline high: 200 - 239, High: >= 240"), use the normal, desirable,
  optimal or sufficient tier. Use null for a limit that isn't printed.
- confidence: 0.0 to 1.0, how sure you are that the test, value and unit are
  right.

Rules:
- Record each test at most once. Rows that aren't tracked tests go in
  other_tests by name, never in results. In particular: the estimated average
  glucose (eAG) and HbA1c in mmol/mol (IFCC) aren't recorded; BUN (urea
  nitrogen) isn't urea; sugar or glucose in urine isn't blood sugar; T3, T4,
  VLDL, ratios and non-HDL cholesterol aren't tracked.
- Fasting, after-meal (PP) and random sugar are different tests: use the label
  printed on the row.
- collected_on: the date the sample was collected, as YYYY-MM-DD. Indian
  reports write the day first: 05/11/2026 is 5 November 2026. If only a report,
  registration or print date is printed, use null.
- Pen marks, circles and handwritten notes don't change the printed values:
  copy what is printed.
- unreadable_parts: short notes on anything you couldn't read.

Never guess. If you can't read a value, leave it null and lower the confidence.
"""


class ExtractedResult(BaseModel):
    test: TestKey
    name_on_report: str
    value: float | None = Field(description="As printed; null if not a plain number")
    unit: str | None = Field(description="As printed; null if none is printed")
    ref_low: float | None
    ref_high: float | None
    confidence: float = Field(description="0.0 to 1.0")


class LabExtraction(BaseModel):
    """The JSON shape Claude must return (structured output)."""

    is_lab_report: bool
    collected_on: str | None = Field(description="Sample collection date, YYYY-MM-DD, or null")
    results: list[ExtractedResult]
    other_tests: list[str]
    unreadable_parts: list[str]


def valid_date(text: str | None) -> str | None:
    """A real calendar date as YYYY-MM-DD, or None (the earner types the date in)."""
    if text is None:
        return None
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def tidy(reading: LabExtraction) -> LabExtraction:
    """The checks the code makes on every reading, before anyone sees it."""
    for r in reading.results:
        r.confidence = min(max(r.confidence, 0.0), 1.0)
    if not reading.is_lab_report:
        reading.results = []  # values from a page that isn't a lab report never reach review
    reading.collected_on = valid_date(reading.collected_on)
    return reading


_default_llm: LlmClient | None = None


def _llm() -> LlmClient:
    global _default_llm
    if _default_llm is None:
        _default_llm = LlmClient()
    return _default_llm


def extract(
    image: bytes, media_type: str, llm: LlmClient | None = None, related_id=None
) -> tuple[LabExtraction | None, CallRecord]:
    """Read one lab report image. Returns (reading or None on failure, call record)."""
    parsed, call = (llm or _llm()).parse(
        purpose=LlmPurpose.lab_extract,
        prompt_version=PROMPT_VERSION,
        system=SYSTEM_PROMPT,
        user_text="Copy the tracked test results from this lab report.",
        output_model=LabExtraction,
        max_tokens=8000,  # room for adaptive thinking plus the JSON
        effort="medium",
        related_id=related_id,
        image=(image, media_type),
    )
    return (None if parsed is None else tidy(parsed)), call
