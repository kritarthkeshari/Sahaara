"""The lab tests the app tracks (SCOPE S14), and the small rules that use them.

Only these tests are read from a lab report and charted. Each one has:
  - a key: stored in lab_results.test_key, and the only words the AI may use
    to name a test (the extraction schema lists exactly these keys)
  - the name the app shows
  - the chart unit, plus other spellings of that same unit ("mg/dl", "gm/dL")
  - a possible range in the chart unit, kept deliberately wide. A value outside
    it can't be real, so it was misread: a slipped decimal point, or a mmol/L
    value read as mg/dL. It only flags the value for the earner to look again.

Nothing here converts units. A value in another unit is kept as printed and is
listed, but not charted.

Why a fixed list: a trend chart needs the same test to have the same key on
every lab's report. The AI maps each printed name ("Glycosylated Haemoglobin")
to a key ("hba1c"); this list is the whole vocabulary it may use.
"""

from collections import Counter
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class LabTest:
    key: str
    name: str
    unit: str  # the chart unit, as the app shows it
    unit_spellings: frozenset[str]  # every spelling of the chart unit, normalised
    low_possible: float
    high_possible: float


def _test(key: str, name: str, unit: str, spellings: set[str], low: float, high: float
          ) -> LabTest:
    return LabTest(key, name, unit, frozenset(spellings), low, high)


MG_DL = {"mg/dl"}

# In display order: sugar first (the demo parent takes metformin), then fats,
# kidney, thyroid, blood, vitamins and salts.
TESTS: dict[str, LabTest] = {t.key: t for t in [
    _test("hba1c", "HbA1c", "%", {"%"}, 3, 20),
    _test("glucose_fasting", "Fasting blood sugar", "mg/dL", MG_DL, 20, 2000),
    _test("glucose_pp", "Blood sugar after a meal (PP)", "mg/dL", MG_DL, 20, 2000),
    _test("glucose_random", "Random blood sugar", "mg/dL", MG_DL, 20, 2000),
    _test("cholesterol_total", "Total cholesterol", "mg/dL", MG_DL, 50, 1000),
    _test("ldl", "LDL cholesterol", "mg/dL", MG_DL, 10, 600),
    _test("hdl", "HDL cholesterol", "mg/dL", MG_DL, 5, 200),
    _test("triglycerides", "Triglycerides", "mg/dL", MG_DL, 20, 5000),
    _test("creatinine", "Creatinine", "mg/dL", MG_DL, 0.1, 20),
    _test("urea", "Urea", "mg/dL", MG_DL, 5, 400),
    _test("uric_acid", "Uric acid", "mg/dL", MG_DL, 0.5, 20),
    _test("tsh", "TSH (thyroid)", "µIU/mL", {"uiu/ml", "miu/l", "mu/l", "uu/ml"}, 0.001, 200),
    _test("hemoglobin", "Haemoglobin", "g/dL", {"g/dl", "gm/dl", "g%", "gm%"}, 2, 25),
    _test("vitamin_d", "Vitamin D (25-OH)", "ng/mL", {"ng/ml"}, 1, 250),
    _test("vitamin_b12", "Vitamin B12", "pg/mL", {"pg/ml"}, 30, 5000),
    _test("sodium", "Sodium", "mmol/L", {"mmol/l", "meq/l"}, 100, 190),
    _test("potassium", "Potassium", "mmol/L", {"mmol/l", "meq/l"}, 1, 10),
]}

TEST_KEYS: list[str] = list(TESTS)

# The same keys, as a type for the AI's output schema and the approval request.
# Written out so it reads plainly; a test checks it matches TESTS.
TestKey = Literal[
    "hba1c", "glucose_fasting", "glucose_pp", "glucose_random", "cholesterol_total", "ldl",
    "hdl", "triglycerides", "creatinine", "urea", "uric_acid", "tsh", "hemoglobin",
    "vitamin_d", "vitamin_b12", "sodium", "potassium",
]

RangePosition = Literal["below", "within", "above", "no_range"]

CONFIDENCE_THRESHOLD = 0.70  # below this, a value is highlighted for review (as on prescriptions)


def normalise_unit(unit: str | None) -> str:
    """'mg / dL' -> 'mg/dl', 'µIU/mL' -> 'uiu/ml'. Only for comparing spellings."""
    if not unit:
        return ""
    text = unit.lower().replace(" ", "").replace(".", "")
    return text.replace("µ", "u").replace("μ", "u")  # micro sign and Greek mu


def is_chart_unit(key: str, unit: str | None) -> bool:
    """Is this the unit the test is charted in (in any of its spellings)?"""
    return normalise_unit(unit) in TESTS[key].unit_spellings


def is_impossible(key: str, value: float | None, unit: str | None) -> bool:
    """True if the value can't be real for this test, so it was probably misread.

    Only checked in the chart unit: a value in another unit isn't charted, and
    nothing here converts it.
    """
    if value is None or not is_chart_unit(key, unit):
        return False
    test = TESTS[key]
    return not test.low_possible <= value <= test.high_possible


def needs_review(key: str, value: float | None, unit: str | None, confidence: float) -> bool:
    """Should the review screen highlight this value? (SCOPE section 8, E6)

    Yes when the model was unsure of it, or when it can't be real for the test.
    The eval scores with this same function, so it measures the app's own flag.
    """
    return confidence < CONFIDENCE_THRESHOLD or is_impossible(key, value, unit)


def review_flags(results: list[dict]) -> list[bool]:
    """The review flag of each value read from one report, in order.

    A value is highlighted when needs_review() says so, or when the same test
    was read twice (for example BUN read as a second urea). The earner then
    keeps the right one: approval refuses a test twice.
    """
    reads = Counter(r["test"] for r in results)
    return [needs_review(r["test"], r["value"], r["unit"], r["confidence"])
            or reads[r["test"]] > 1 for r in results]


def range_position(value: float, ref_low: float | None, ref_high: float | None
                   ) -> RangePosition:
    """Where the value sits against the lab's own printed range.

    Only a label for the chart and the table. It never raises an alert and the
    app gives no advice about it.
    """
    if ref_low is None and ref_high is None:
        return "no_range"
    if ref_low is not None and value < ref_low:
        return "below"
    if ref_high is not None and value > ref_high:
        return "above"
    return "within"
