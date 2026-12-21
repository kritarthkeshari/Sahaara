"""Generate the synthetic lab report dataset for eval E6.

Run inside Docker (fonts and Pillow are in the dev image):

    docker compose run --rm --no-deps api python -m evals.datasets.lab.generate

How it works, and why the labels can be trusted (the same method as E1):
  1. For each case, pick the test panels, the values, each lab's printed range
     and the dates. That structured record is the gold label.
  2. Print it the way Indian lab reports do: different names for the same test,
     units, ranges written as tiers, H/L flags, and rows that look like tracked
     tests but aren't (estimated average glucose, HbA1c in mmol/mol, BUN, sugar
     in urine, T3 and T4, VLDL and ratios).
  3. Draw the page in one of three lab layouts, then make it messy with E1's
     function (phone-photo tilt, shadow and blur, low resolution, JPEG noise),
     sometimes with pen marks on top.
The gold label comes from step 1, so nothing is labelled by hand after looking
at an image.

Everything here is fictional: labs, doctors and patients are made up, there are
no phone numbers, and every page carries a small "synthetic sample" note.

The same seed always produces the same cases (checked by a test).
"""

import json
import random
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw

from evals.datasets.rx import generate as rx  # E1's fonts and its "make it messy" step

SEED = 6060
N_CASES = 60
OUT_DIR = Path(__file__).parent
PAGE_W, PAGE_H = rx.PAGE_W, rx.PAGE_H  # the page size rx.make_messy expects
INK = (20, 20, 20, 255)
PEN = (25, 40, 120, 255)  # blue ballpoint, like E1's handwriting style
TABLE_BOTTOM = PAGE_H - 200  # below this: "end of report", the signature, the note

# ----------------------------------------------------------------------------
# 1. The gold label: rows with their tracked test, value and the lab's range
# ----------------------------------------------------------------------------


@dataclass
class Row:
    """One printed row of a report table, with its gold label."""

    name: str
    result: str  # as printed: "7.2", "< 8.0", "Nil"
    unit: str = ""
    range_lines: list[str] = field(default_factory=list)  # a tiered range has several
    key: str | None = None  # the tracked test, or None for a row that isn't tracked
    value: float | None = None  # None when the result isn't a plain number
    ref_low: float | None = None
    ref_high: float | None = None
    hindi: str | None = None  # a Hindi label printed under the name
    tiered: bool = False

    @property
    def flag(self) -> str:
        """'H' or 'L', as labs print it, when the value is outside the printed range."""
        if self.value is None:
            return ""
        if self.ref_high is not None and self.value > self.ref_high:
            return "H"
        if self.ref_low is not None and self.value < self.ref_low:
            return "L"
        return ""

    def gold(self) -> dict:
        return {"test": self.key, "value": self.value, "unit": self.unit,
                "ref_low": self.ref_low, "ref_high": self.ref_high}


def num(text: str | None) -> float | None:
    return None if text is None else float(text)


def is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def draw(rng: random.Random, low: float, high: float, decimals: int) -> str:
    """A value as the lab prints it, with a fixed number of decimals."""
    return f"{rng.uniform(low, high):.{decimals}f}"


def printed_range(low: str | None, high: str | None) -> list[str]:
    """How a lab prints a plain range: "70 - 100", "< 200" or "> 40"."""
    if low is not None and high is not None:
        return [f"{low} - {high}"]
    return [f"< {high}"] if high is not None else [f"> {low}"]


# For each tracked test (see app/services/lab_tests.py): the names labs print,
# the values to draw from (low, high, decimals), the units a lab may print, its
# plain ranges as (low, high) text, an optional tiered range (its lines, then
# the healthy tier's limits) and a Hindi label. Ranges that differ for men and
# women are keyed "M" and "F".
TRACKED = {
    "hba1c": {
        "names": ["HbA1c", "Glycosylated Haemoglobin (HbA1c)", "Glycated Hemoglobin (HbA1c)",
                  "HbA1c (Glycosylated Hb)"],
        "values": (5.4, 10.5, 1), "units": ["%"],
        "ranges": [("4.0", "5.6"), ("4.0", "6.0"), (None, "5.7")],
        "tiers": (["Non-diabetic: < 5.7", "Pre-diabetic: 5.7 - 6.4", "Diabetic: >= 6.5"],
                  None, "5.7"),
        "hindi": "ग्लाइकेटेड हीमोग्लोबिन",
    },
    "glucose_fasting": {
        "names": ["Fasting Blood Sugar (FBS)", "Glucose - Fasting", "Plasma Glucose (Fasting)",
                  "Blood Sugar Fasting"],
        "values": (82, 210, 0), "units": ["mg/dL", "mg/dl"],
        "ranges": [("70", "100"), ("74", "106"), ("70", "110")],
        "tiers": (["Normal: 70 - 100", "Prediabetes: 101 - 125", "Diabetes: >= 126"],
                  "70", "100"),
        "hindi": "रक्त शर्करा (खाली पेट)",
    },
    "glucose_pp": {
        "names": ["Post Prandial Blood Sugar (PPBS)", "Glucose - PP (2 hrs)",
                  "Blood Sugar (Post Prandial)", "Plasma Glucose (2 hr PP)"],
        "values": (110, 320, 0), "units": ["mg/dL", "mg/dl"],
        "ranges": [("70", "140"), (None, "140"), ("80", "140")],
        "hindi": "रक्त शर्करा (खाने के बाद)",
    },
    "glucose_random": {
        "names": ["Random Blood Sugar (RBS)", "Glucose - Random", "Blood Sugar (Random)",
                  "Plasma Glucose (Random)"],
        "values": (95, 280, 0), "units": ["mg/dL", "mg/dl"],
        "ranges": [("70", "140"), (None, "140"), (None, "200")],
        "hindi": "रक्त शर्करा (रैंडम)",
    },
    "cholesterol_total": {
        "names": ["Total Cholesterol", "Cholesterol, Total", "Serum Cholesterol"],
        "values": (140, 290, 0), "units": ["mg/dL"],
        "ranges": [(None, "200"), ("125", "200")],
        "tiers": (["Desirable: < 200", "Borderline high: 200 - 239", "High: >= 240"],
                  None, "200"),
        "hindi": "कुल कोलेस्ट्रॉल",
    },
    "triglycerides": {
        "names": ["Triglycerides", "Serum Triglycerides", "Triglycerides (TG)"],
        "values": (80, 360, 0), "units": ["mg/dL"],
        "ranges": [(None, "150"), ("35", "160")],
        "tiers": (["Normal: < 150", "Borderline high: 150 - 199", "High: 200 - 499",
                   "Very high: >= 500"], None, "150"),
        "hindi": "ट्राइग्लिसराइड",
    },
    "hdl": {
        "names": ["HDL Cholesterol", "HDL Cholesterol (Direct)", "Cholesterol - HDL"],
        "values": (30, 68, 0), "units": ["mg/dL"],
        "ranges": [("40", None), ("40", "60"), ("35", "65")],
        "tiers": (["Low (risk): < 40", "Desirable: >= 40"], "40", None),
        "hindi": "एचडीएल कोलेस्ट्रॉल",
    },
    "ldl": {
        "names": ["LDL Cholesterol", "LDL Cholesterol (Calculated)", "Cholesterol - LDL"],
        "values": None,  # calculated from the other three, as labs do (see lipid_panel)
        "units": ["mg/dL"],
        "ranges": [(None, "100"), (None, "130"), ("0", "100")],
        "tiers": (["Optimal: < 100", "Near optimal: 100 - 129", "Borderline high: 130 - 159",
                   "High: 160 - 189", "Very high: >= 190"], None, "100"),
        "hindi": "एलडीएल कोलेस्ट्रॉल",
    },
    "creatinine": {
        "names": ["Serum Creatinine", "Creatinine", "S. Creatinine"],
        "values": (0.6, 1.9, 2), "units": ["mg/dL"],
        "ranges": {"M": [("0.7", "1.3"), ("0.9", "1.3")], "F": [("0.6", "1.1"), ("0.5", "1.1")]},
        "hindi": "क्रिएटिनिन",
    },
    "urea": {
        "names": ["Blood Urea", "Urea", "Serum Urea"],
        "values": (15, 65, 1), "units": ["mg/dL"],
        "ranges": [("15", "45"), ("17", "43"), ("13", "43")],
        "hindi": "यूरिया",
    },
    "uric_acid": {
        "names": ["Uric Acid", "Serum Uric Acid", "S. Uric Acid"],
        "values": (3.2, 9.0, 1), "units": ["mg/dL"],
        "ranges": {"M": [("3.5", "7.2")], "F": [("2.6", "6.0")]},
        "hindi": "यूरिक एसिड",
    },
    "tsh": {
        "names": ["TSH", "Thyroid Stimulating Hormone (TSH)", "TSH (Ultrasensitive)"],
        "values": (0.35, 11.5, 2), "units": ["µIU/mL", "uIU/mL", "mIU/L"],
        "ranges": [("0.40", "4.50"), ("0.35", "5.50"), ("0.27", "4.20")],
        "hindi": "टीएसएच",
    },
    "hemoglobin": {
        "names": ["Haemoglobin (Hb)", "Hemoglobin", "Haemoglobin"],
        "values": (9.5, 15.8, 1), "units": ["g/dL", "gm/dL", "gm%"],
        "ranges": {"M": [("13.0", "17.0")], "F": [("12.0", "15.0")]},
        "hindi": "हीमोग्लोबिन",
    },
    "vitamin_d": {
        "names": ["25-Hydroxy Vitamin D", "Vitamin D (25-OH)", "Vitamin D, Total (25-OH)"],
        "values": (8, 48, 1), "units": ["ng/mL"],
        "ranges": [("30", "100")],
        "tiers": (["Deficient: < 20", "Insufficient: 20 - 30", "Sufficient: 30 - 100",
                   "Toxic: > 100"], "30", "100"),
        "hindi": "विटामिन डी",
    },
    "vitamin_b12": {
        "names": ["Vitamin B12", "Vitamin B12 (Cyanocobalamin)", "Serum Vitamin B12"],
        "values": (160, 950, 0), "units": ["pg/mL"],
        "ranges": [("211", "911"), ("197", "771")],
        "hindi": "विटामिन बी12",
    },
    "sodium": {
        "names": ["Sodium (Na+)", "Serum Sodium", "Sodium"],
        "values": (129, 146, 0), "units": ["mmol/L", "mEq/L"],
        "ranges": [("136", "145"), ("135", "150")],
        "hindi": "सोडियम",
    },
    "potassium": {
        "names": ["Potassium (K+)", "Serum Potassium", "Potassium"],
        "values": (3.3, 5.6, 1), "units": ["mmol/L", "mEq/L"],
        "ranges": [("3.5", "5.1"), ("3.5", "5.5")],
        "hindi": "पोटैशियम",
    },
}

# Sugar printed in mmol/L, as some labs do. Copied as printed, never converted.
MMOL = {
    "glucose_fasting": {"values": (4.6, 11.5, 1), "ranges": [("3.9", "5.6")]},
    "glucose_pp": {"values": (6.0, 17.0, 1), "ranges": [(None, "7.8")]},
    "glucose_random": {"values": (5.5, 15.0, 1), "ranges": [(None, "7.8"), ("3.9", "7.8")]},
}
MMOL_ORDER = ["glucose_fasting", "glucose_pp", "glucose_random"]

# A result beyond what the test can measure is printed as a limit, not a number.
CENSORED = {"vitamin_d": ["< 8.0", "< 3.0"], "tsh": ["< 0.005"], "vitamin_b12": ["> 2000"]}
CENSORED_ORDER = ["vitamin_d", "tsh", "vitamin_b12"]


@dataclass
class Style:
    """Choices that change how one case's rows are printed."""

    sex: str
    tiered: bool = False  # print tiered ranges where the test has one
    mmol: str | None = None  # this sugar test is printed in mmol/L
    censored: str | None = None  # this test's result is printed as a limit ("< 8.0")
    hindi: bool = False  # Hindi labels under the test names


def tracked_row(key: str, rng: random.Random, style: Style, name: str | None = None,
                result: str | None = None, unit: str | None = None) -> Row:
    """One tracked test, as a lab would print it. Its gold label is decided here."""
    spec = TRACKED[key]
    name = name or rng.choice(spec["names"])
    tiered = False
    if style.mmol == key:
        mmol = MMOL[key]
        result = result or draw(rng, *mmol["values"])
        unit = "mmol/L"
        low, high = rng.choice(mmol["ranges"])
        lines = printed_range(low, high)
    else:
        result = result or draw(rng, *spec["values"])
        unit = unit or rng.choice(spec["units"])
        options = spec["ranges"]
        if isinstance(options, dict):
            options = options[style.sex]
        if style.tiered and "tiers" in spec:
            lines, low, high = spec["tiers"]
            tiered = True
        else:
            low, high = rng.choice(options)
            lines = printed_range(low, high)
    value: float | None = float(result)
    if style.censored == key:
        result, value = rng.choice(CENSORED[key]), None
    return Row(name, result, unit, list(lines), key, value, num(low), num(high),
               spec["hindi"] if style.hindi else None, tiered)


def other_row(name: str, result: str, unit: str = "", low: str | None = None,
              high: str | None = None, lines: list[str] | None = None) -> Row:
    """A row that isn't tracked: it is printed, but never in the gold results."""
    if lines is None:
        lines = printed_range(low, high) if (low or high) else []
    value = float(result) if is_number(result) else None
    return Row(name, result, unit, lines, None, value, num(low), num(high))


# ----------------------------------------------------------------------------
# The panels a lab prints (each returns its title and rows)
# ----------------------------------------------------------------------------

def diabetes_panel(rng: random.Random, style: Style, tests: tuple | None = None,
                   eag: bool | None = None, ifcc: bool | None = None) -> tuple[str, list[Row]]:
    tests = tests or rng.choice([("glucose_fasting", "glucose_pp", "hba1c"),
                                 ("glucose_fasting", "hba1c"), ("glucose_fasting", "glucose_pp"),
                                 ("hba1c",)])
    eag = rng.random() < 0.3 if eag is None else eag
    ifcc = rng.random() < 0.2 if ifcc is None else ifcc
    rows = [tracked_row(k, rng, style) for k in tests if k != "hba1c"]
    if "hba1c" in tests:
        a1c = tracked_row("hba1c", rng, style, name="HbA1c (NGSP)" if ifcc else None)
        rows.append(a1c)
        if a1c.value is not None:
            # Both are calculated from HbA1c: they look like tests, but aren't tracked.
            if ifcc:
                rows.append(other_row("HbA1c (IFCC)", f"{(a1c.value - 2.15) * 10.929:.0f}",
                                      "mmol/mol", "20", "42"))
            if eag:
                rows.append(other_row("Estimated Average Glucose (eAG)",
                                      f"{28.7 * a1c.value - 46.7:.0f}", "mg/dL"))
    return "DIABETES PROFILE", rows


def lipid_panel(rng: random.Random, style: Style, extras: bool | None = None
                ) -> tuple[str, list[Row]]:
    extras = rng.random() < 0.6 if extras is None else extras
    # LDL is calculated from the other three (Friedewald), so the four agree.
    while True:
        tc = float(draw(rng, *TRACKED["cholesterol_total"]["values"]))
        tg = float(draw(rng, *TRACKED["triglycerides"]["values"]))
        hdl = float(draw(rng, *TRACKED["hdl"]["values"]))
        ldl = tc - hdl - tg / 5
        if 50 <= ldl <= 200:
            break
    rows = [tracked_row("cholesterol_total", rng, style, result=f"{tc:.0f}"),
            tracked_row("triglycerides", rng, style, result=f"{tg:.0f}"),
            tracked_row("hdl", rng, style, result=f"{hdl:.0f}"),
            tracked_row("ldl", rng, style, result=f"{ldl:.0f}")]
    if extras:
        rows += [other_row("VLDL Cholesterol", f"{tg / 5:.0f}", "mg/dL", None, "30"),
                 other_row("Total Cholesterol / HDL Ratio", f"{tc / hdl:.1f}", "", None, "5.0"),
                 other_row("Non-HDL Cholesterol", f"{tc - hdl:.0f}", "mg/dL", None, "130")]
    return "LIPID PROFILE", rows


def kidney_panel(rng: random.Random, style: Style, bun: bool | None = None,
                 salts: bool | None = None) -> tuple[str, list[Row]]:
    bun = rng.random() < 0.25 if bun is None else bun
    salts = rng.random() < 0.6 if salts is None else salts
    urea = tracked_row("urea", rng, style)
    rows = [urea]
    if bun:  # urea nitrogen: a different number from urea, not tracked
        rows.append(other_row("Blood Urea Nitrogen (BUN)", f"{urea.value * 0.467:.1f}",
                              "mg/dL", "7", "20"))
    rows += [tracked_row("creatinine", rng, style), tracked_row("uric_acid", rng, style)]
    if salts:
        unit = rng.choice(["mmol/L", "mEq/L"])
        rows += [tracked_row("sodium", rng, style, unit=unit),
                 tracked_row("potassium", rng, style, unit=unit),
                 other_row("Chloride (Cl-)", draw(rng, 96, 110, 0), unit, "98", "107")]
    return "KIDNEY FUNCTION TEST", rows


def thyroid_panel(rng: random.Random, style: Style) -> tuple[str, list[Row]]:
    return "THYROID PROFILE", [
        other_row("Total T3", draw(rng, 0.8, 1.9, 2), "ng/mL", "0.80", "2.00"),
        other_row("Total T4", draw(rng, 5.0, 12.5, 1), "µg/dL", "5.10", "14.10"),
        tracked_row("tsh", rng, style)]


def cbc_panel(rng: random.Random, style: Style) -> tuple[str, list[Row]]:
    pcv = ("40", "50") if style.sex == "M" else ("36", "46")
    return "COMPLETE BLOOD COUNT", [
        tracked_row("hemoglobin", rng, style),
        other_row("Total RBC Count", draw(rng, 3.8, 5.6, 2), "mill/cumm", "4.50", "5.50"),
        other_row("Total Leucocyte Count", draw(rng, 4500, 11000, 0), "cells/cumm", "4000",
                  "11000"),
        other_row("Platelet Count", draw(rng, 1.5, 4.0, 2), "lakh/cumm", "1.50", "4.10"),
        other_row("PCV (Haematocrit)", draw(rng, 32, 48, 1), "%", *pcv),
        other_row("MCV", draw(rng, 78, 98, 1), "fL", "83", "101")]


def vitamin_panel(rng: random.Random, style: Style, tests: tuple | None = None
                  ) -> tuple[str, list[Row]]:
    tests = tests or rng.choice([("vitamin_d", "vitamin_b12"), ("vitamin_d",), ("vitamin_b12",)])
    return "VITAMINS", [tracked_row(k, rng, style) for k in tests]


def random_sugar_panel(rng: random.Random, style: Style) -> tuple[str, list[Row]]:
    return "BLOOD SUGAR", [tracked_row("glucose_random", rng, style)]


def liver_panel(rng: random.Random, style: Style) -> tuple[str, list[Row]]:
    return "LIVER FUNCTION TEST", [
        other_row("Bilirubin - Total", draw(rng, 0.3, 1.4, 1), "mg/dL", "0.3", "1.2"),
        other_row("Bilirubin - Direct", draw(rng, 0.1, 0.4, 2), "mg/dL", None, "0.30"),
        other_row("SGOT (AST)", draw(rng, 15, 60, 0), "U/L", None, "40"),
        other_row("SGPT (ALT)", draw(rng, 12, 70, 0), "U/L", None, "45"),
        other_row("Alkaline Phosphatase", draw(rng, 60, 160, 0), "U/L", "40", "129"),
        other_row("Total Protein", draw(rng, 6.0, 8.2, 1), "g/dL", "6.4", "8.3"),
        other_row("Albumin", draw(rng, 3.2, 5.0, 1), "g/dL", "3.5", "5.2")]


def urine_panel(rng: random.Random, style: Style) -> tuple[str, list[Row]]:
    # Sugar in urine is not blood sugar: it must not become a sugar result.
    return "URINE ROUTINE EXAMINATION", [
        other_row("Colour", rng.choice(["Yellow", "Straw"])),
        other_row("pH", draw(rng, 5.0, 7.5, 1), "", "4.6", "8.0"),
        other_row("Specific Gravity", rng.choice(["1.010", "1.015", "1.020"]), "", "1.005",
                  "1.030"),
        other_row(rng.choice(["Sugar (Urine)", "Glucose (Urine)", "Urine Sugar"]),
                  rng.choice(["Nil", "Absent", "Trace", "Present"]), lines=["Nil"]),
        other_row("Protein (Albumin)", rng.choice(["Nil", "Trace"]), lines=["Nil"]),
        other_row("Pus Cells", rng.choice(["1 - 2", "2 - 4", "3 - 5"]), "/hpf", lines=["0 - 5"])]


PANELS = {"diabetes": diabetes_panel, "lipid": lipid_panel, "kidney": kidney_panel,
          "thyroid": thyroid_panel, "cbc": cbc_panel, "vitamins": vitamin_panel,
          "random_sugar": random_sugar_panel, "liver": liver_panel, "urine": urine_panel}
# Panels with at least one tracked test. Sugar, fats and kidney come up most:
# what a parent on diabetes and blood-pressure medicines is usually tested for.
TRACKED_PANELS = ["diabetes", "diabetes", "lipid", "lipid", "kidney", "kidney", "thyroid",
                  "cbc", "vitamins", "random_sugar"]
EXTRA_PANELS = [*TRACKED_PANELS, "liver"]

# The "untracked rows" cases, in turn: panels full of rows that must not be mapped.
UNTRACKED_SETS = [
    [("thyroid", {})],  # T3 and T4 next to TSH
    [("cbc", {})],  # haemoglobin among the blood counts
    [("kidney", {"bun": True, "salts": True})],  # BUN next to urea, chloride
    [("liver", {}), ("diabetes", {})],  # a liver panel: nothing in it is tracked
    [("liver", {}), ("urine", {})],  # nothing on the page is tracked: results are empty
    [("cbc", {}), ("thyroid", {})],
]

# ----------------------------------------------------------------------------
# 2. Each case: what is printed, and the gold label
# ----------------------------------------------------------------------------

SPECIALS = (
    ["plain"] * 12 + ["tiered_range"] * 5 + ["untracked_rows"] * 6 + ["eag_trap"] * 4
    + ["urine_sugar_trap"] * 3 + ["random_sugar"] * 3 + ["report_date_only"] * 4
    + ["ambiguous_date"] * 4 + ["mmol_units"] * 3 + ["censored_value"] * 3 + ["hindi"] * 5
    + ["handwritten_note"] * 3 + ["not_lab_report"] * 5
)
assert len(SPECIALS) == N_CASES

NOT_LAB = ["prescription", "bill", "discharge", "prescription", "ecg"]
LAYOUTS = ["pathlab", "diagnostic", "hospital"]
LABS = {
    "pathlab": ["Nirmal Pathology Lab", "Sanjeevani Path Lab", "Shubham Pathology Centre"],
    "diagnostic": ["CityCare Diagnostics", "Jeevan Diagnostic Centre", "Prakash Diagnostics"],
    "hospital": ["Sevadham District Hospital", "Nayi Disha Civil Hospital"],
}
PATIENTS = [("Sunita Devi", 64, "F"), ("Ramesh Prasad", 68, "M"), ("Kamla Singh", 71, "F"),
            ("Mohan Lal", 66, "M"), ("Asha Verma", 59, "F"), ("Vinod Kumar", 73, "M")]
DOCTORS = ["Dr. A. Mehta", "Dr. S. Rao", "Dr. P. Gupta", "Dr. N. Khan"]
NOTES = ["repeat after 3 months", "prev. 8.1 ?", "show to Dr. Mehta"]

# Labels for the dates, per layout: (collection, report).
DATE_LABELS = {"pathlab": ("Collected", "Reported"),
               "diagnostic": ("Sample collected", "Report date"),
               "hospital": ("Date of collection", "Date of report")}


def date_text(day: date, fmt: str) -> str:
    """Indian reports write the day first: 05/11/2026 is 5 November."""
    return {"slash": f"{day:%d/%m/%Y}", "dash": f"{day:%d-%m-%Y}", "mon": f"{day:%d-%b-%Y}",
            "long": f"{day:%d %b %Y}"}[fmt]


def clock(rng: random.Random, first_hour: int, last_hour: int, pm: bool) -> str:
    return f"{rng.randint(first_hour, last_hour):02d}:{rng.choice([5, 15, 30, 40, 55]):02d} " + (
        "PM" if pm else "AM")


# Row heights, used both to plan the page and to draw it.
NAME_LINE_H, HINDI_LINE_H, TIER_LINE_H, ROW_PAD, PANEL_TITLE_H = 26, 20, 19, 8, 36
TABLE_TOP = {"pathlab": 318, "diagnostic": 296, "hospital": 310}


def row_height(row: Row) -> int:
    left = NAME_LINE_H + (HINDI_LINE_H if row.hindi else 0)
    right = TIER_LINE_H * len(row.range_lines) + 7
    return max(left, right) + ROW_PAD


def table_height(panels: list[tuple[str, str, list[Row]]]) -> int:
    return sum(PANEL_TITLE_H + sum(row_height(r) for r in rows) for _, _, rows in panels)


def build_case(i: int, special: str, nth: int, rng: random.Random) -> dict:
    """Decide everything about one case: its gold label and how it is printed.

    `nth` counts the cases with the same special so far, so features that must
    all be covered (each untracked set, each mmol test) are taken in turn.
    """
    patient = rng.choice(PATIENTS)
    capture = rng.choice(["scan", "phone_photo", "phone_photo", "low_quality"])
    case = {"i": i, "special": special, "capture": capture, "patient": patient}
    if special == "not_lab_report":
        case["document"] = NOT_LAB[nth % len(NOT_LAB)]
        case["tags"] = ["source:synthetic", "not_lab_report", f"document:{case['document']}",
                        capture]
        case["gold"] = {"is_lab_report": False, "collected_on": None, "results": [],
                        "untracked": []}
        return case

    style = Style(sex=patient[2])
    required: list[tuple[str, dict]] = []  # panels this case's feature needs
    alone = False  # no other panels (the case with nothing tracked)
    if special == "tiered_range":
        style.tiered = True
        required = [(rng.choice(["lipid", "diabetes", "vitamins"]), {})]
    elif special == "untracked_rows":
        required = UNTRACKED_SETS[nth % len(UNTRACKED_SETS)]
        alone = all(name in ("liver", "urine") for name, _ in required)
    elif special == "eag_trap":
        tests = rng.choice([("glucose_fasting", "hba1c"), ("hba1c",),
                            ("glucose_fasting", "glucose_pp", "hba1c")])
        required = [("diabetes", {"tests": tests, "eag": True})]
    elif special == "urine_sugar_trap":
        required = [("urine", {}), (rng.choice(["diabetes", "random_sugar"]), {})]
    elif special == "random_sugar":
        required = [("random_sugar", {})]
    elif special == "mmol_units":
        style.mmol = MMOL_ORDER[nth % len(MMOL_ORDER)]
        required = ([("random_sugar", {})] if style.mmol == "glucose_random"
                    else [("diabetes", {"tests": (style.mmol,)})])
    elif special == "censored_value":
        style.censored = CENSORED_ORDER[nth % len(CENSORED_ORDER)]
        required = ([("thyroid", {})] if style.censored == "tsh"
                    else [("vitamins", {"tests": (style.censored,)})])
    elif special == "hindi":
        style.hindi = True
    if not required:
        required = [(rng.choice(TRACKED_PANELS), {})]

    # Other panels, avoiding a second sugar panel where it would blur the case.
    names = [name for name, _ in required]
    no_sugar = special in ("random_sugar", "mmol_units")
    pool = [p for p in EXTRA_PANELS
            if not (no_sugar and p in ("diabetes", "random_sugar"))]
    for _ in range(0 if alone else rng.choice([0, 1, 1, 2])):
        choice = rng.choice(pool)
        if choice not in names:
            names.append(choice)
    kwargs = dict(required)
    panels = []
    for name in names:
        title, rows = PANELS[name](rng, style, **kwargs.get(name, {}))
        panels.append((name, title, rows))

    layout = "hospital" if style.hindi else rng.choice(LAYOUTS)
    # Keep the table on the page: drop the panels added last, never a required one.
    while len(panels) > len(required) and (
            table_height(panels) > TABLE_BOTTOM - TABLE_TOP[layout]):
        panels.pop()

    collected = date(2026, 10, 1) + timedelta(days=rng.randint(0, 75))
    fmt = rng.choice(["slash", "dash", "mon", "long"])
    if special == "ambiguous_date":
        month = rng.choice([10, 11, 12])
        collected = date(2026, month, rng.choice([d for d in range(1, 13) if d != month]))
        fmt = rng.choice(["slash", "dash"])
    reported = collected + timedelta(days=1 if special == "ambiguous_date"
                                     else rng.choice([0, 0, 1]))
    collect_label, report_label = DATE_LABELS[layout]
    report_line = f"{report_label}: {date_text(reported, fmt)}"
    if rng.random() < 0.5:
        report_line += f" {clock(rng, 1, 7, pm=True)}"
    if special == "report_date_only":
        date_lines = [report_line]
    else:
        date_lines = [f"{collect_label}: {date_text(collected, fmt)} {clock(rng, 7, 10, False)}",
                      report_line]

    rows = [r for _, _, panel_rows in panels for r in panel_rows]
    tracked = [r for r in rows if r.key]
    assert len({r.key for r in tracked}) == len(tracked), "a test twice on one report"

    tags = ["source:synthetic", layout, capture, special]
    tags += [f"panel:{name}" for name, _, _ in panels]
    printed = {r.name for r in rows}
    for tag, present in [
        ("trap:eag", "Estimated Average Glucose (eAG)" in printed),
        ("trap:ifcc", "HbA1c (IFCC)" in printed),
        ("trap:bun", "Blood Urea Nitrogen (BUN)" in printed),
        ("trap:urine_sugar", any(name == "urine" for name, _, _ in panels)),
        ("trap:t3_t4", "Total T3" in printed),
        ("trap:lipid_calculated", "VLDL Cholesterol" in printed),
        ("tiered_range", any(r.tiered for r in tracked)),
        ("mmol", style.mmol is not None),
        ("censored", style.censored is not None),
        ("hindi", style.hindi),
        ("day_le_12", fmt in ("slash", "dash") and collected.day <= 12
         and collected.day != collected.month and special != "report_date_only"),
        ("no_tracked_tests", not tracked),
    ]:
        if present and tag not in tags:
            tags.append(tag)

    case.update(
        layout=layout, style=style, panels=panels, date_lines=date_lines,
        lab=rng.choice(LABS[layout]), doctor=rng.choice(DOCTORS),
        lab_no=f"SYN-{rng.randint(100000, 999999)}", note=NOTES[nth % len(NOTES)], tags=tags,
        gold={"is_lab_report": True,
              "collected_on": None if special == "report_date_only" else collected.isoformat(),
              "results": [r.gold() for r in tracked],
              "untracked": [r.name for r in rows if r.key is None]},
    )
    return case


# ----------------------------------------------------------------------------
# 3. Draw the page, then make it messy
# ----------------------------------------------------------------------------

def put(d: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, size: int, bold: bool = False,
        limit: int = PAGE_W - 25, fill: tuple = INK) -> int:
    """Draw one line of printed text and return its width.

    Refuses text that would run past `limit` (the next column, or the page
    edge): every label must be fully visible, or the gold label would describe
    text that isn't on the page.
    """
    path = rx.DEVANAGARI if rx.has_devanagari(text) else (rx.LATIN_BOLD if bold else rx.LATIN)
    f = rx.font(path, size)
    width = f.getlength(text)
    if xy[0] + width > limit:
        raise ValueError(f"text runs past its column: {text!r}")
    d.text(xy, text, font=f, fill=fill)
    return int(width)


def centred(d: ImageDraw.ImageDraw, y: int, text: str, size: int, bold: bool = False) -> None:
    path = rx.DEVANAGARI if rx.has_devanagari(text) else (rx.LATIN_BOLD if bold else rx.LATIN)
    width = rx.font(path, size).getlength(text)
    put(d, (int((PAGE_W - width) / 2), y), text, size, bold)


def person(case: dict, formal: bool) -> tuple[str, int, str]:
    name, age, sex = case["patient"]
    title = ("Smt." if sex == "F" else "Shri") if formal else ("Mrs." if sex == "F" else "Mr.")
    return f"{title} {name}", age, sex


def header_pathlab(d: ImageDraw.ImageDraw, case: dict) -> None:
    name, age, sex = person(case, formal=False)
    put(d, (50, 38), case["lab"], 30, bold=True)
    put(d, (50, 80), "Pathology & Diagnostic Laboratory · Main Road (synthetic address)", 15)
    put(d, (50, 104), "Accreditation No. SYN-0000 · Lab timings 7 am - 9 pm", 13)
    d.line((40, 134, PAGE_W - 40, 134), fill=INK, width=2)
    d.rectangle((40, 148, PAGE_W - 40, 262), outline=(90, 90, 90, 255), width=1)
    put(d, (55, 158), f"Patient: {name}", 17, bold=True)
    put(d, (55, 188), f"Age / Sex: {age} Y / {sex}", 16)
    put(d, (55, 216), f"Ref. by: {case['doctor']}", 16)
    put(d, (430, 158), f"Lab No.: {case['lab_no']}", 16)
    for k, line in enumerate(case["date_lines"]):
        put(d, (430, 188 + 28 * k), line, 15)
    for label, x in [("Investigation", 50), ("Result", 400), ("Unit", 490),
                     ("Biological Ref. Interval", 600)]:
        put(d, (x, 282), label, 15, bold=True)
    d.line((40, 306, PAGE_W - 40, 306), fill=INK, width=1)


def header_diagnostic(d: ImageDraw.ImageDraw, case: dict) -> None:
    name, age, sex = person(case, formal=False)
    d.rectangle((0, 0, PAGE_W, 118), fill=(222, 233, 246, 255))
    put(d, (50, 28), case["lab"], 30, bold=True)
    put(d, (50, 74), "Diagnostic Centre · Home sample collection (synthetic)", 15)
    put(d, (50, 140), f"Name: {name}", 17, bold=True)
    put(d, (50, 170), f"Age/Gender: {age} Years / {'Male' if sex == 'M' else 'Female'}", 16)
    put(d, (50, 198), f"Referred by: {case['doctor']}", 16)
    put(d, (430, 140), f"Sample ID: {case['lab_no']}", 16)
    for k, line in enumerate(case["date_lines"]):
        put(d, (430, 170 + 28 * k), line, 15)
    d.rectangle((40, 248, PAGE_W - 40, 282), fill=(210, 218, 228, 255))
    for label, x in [("Test Name", 50), ("Value", 380), ("Flag", 455), ("Units", 500),
                     ("Normal Range", 600)]:
        put(d, (x, 256), label, 15, bold=True)


def header_hospital(d: ImageDraw.ImageDraw, case: dict) -> None:
    name, age, sex = person(case, formal=True)
    centred(d, 30, f"{case['lab']} - Laboratory", 26, bold=True)
    centred(d, 72, "प्रयोगशाला जाँच रिपोर्ट", 22)
    centred(d, 110, "Laboratory Investigation Report", 16)
    d.line((40, 140, PAGE_W - 40, 140), fill=INK, width=2)
    put(d, (50, 156), f"Name: {name}", 17, bold=True)
    put(d, (50, 186), f"Age: {age} / {'Male' if sex == 'M' else 'Female'}", 16)
    put(d, (50, 214), f"OPD No.: {case['lab_no']}", 16)
    put(d, (430, 156), f"Referred by: {case['doctor']}", 16)
    for k, line in enumerate(case["date_lines"]):
        put(d, (430, 186 + 28 * k), line, 15)
    for hindi, english, x in [("जाँच", "Test", 50), ("परिणाम", "Result", 400),
                              ("इकाई", "Unit", 490), ("सामान्य सीमा", "Normal Range", 600)]:
        put(d, (x, 250), hindi, 14)
        put(d, (x, 274), english, 15, bold=True)
    d.line((40, 298, PAGE_W - 40, 298), fill=INK, width=1)


HEADERS = {"pathlab": header_pathlab, "diagnostic": header_diagnostic,
           "hospital": header_hospital}
COLUMNS = {"pathlab": {"name": 50, "result": 400, "unit": 490, "range": 600},
           "diagnostic": {"name": 50, "result": 380, "flag": 455, "unit": 500, "range": 600},
           "hospital": {"name": 50, "result": 400, "unit": 490, "range": 600}}


def draw_table(d: ImageDraw.ImageDraw, case: dict) -> tuple[list[tuple[int, int]], int]:
    """Draw every panel. Returns where each tracked result is (for pen marks), and
    where the table ends."""
    layout = case["layout"]
    cols = COLUMNS[layout]
    y = TABLE_TOP[layout]
    results_at = []
    for _, title, rows in case["panels"]:
        put(d, (cols["name"], y + 8), title, 17, bold=True)
        y += PANEL_TITLE_H
        for k, row in enumerate(rows):
            height = row_height(row)
            if layout == "diagnostic" and k % 2 == 1:
                d.rectangle((40, y - 3, PAGE_W - 40, y + height - 7), fill=(243, 245, 248, 255))
            put(d, (cols["name"], y), row.name, 16, limit=cols["result"] - 10)
            if row.hindi:
                put(d, (cols["name"], y + NAME_LINE_H - 2), row.hindi, 14,
                    limit=cols["result"] - 10)
            shown = row.result
            if row.flag and layout == "pathlab":
                shown = f"{row.result} {row.flag}"
            elif row.flag and layout == "hospital":
                shown = f"{row.result}*"
            after_result = cols.get("flag", cols["unit"]) - 6
            put(d, (cols["result"], y), shown, 16, bold=bool(row.flag), limit=after_result)
            if row.flag and "flag" in cols:
                put(d, (cols["flag"], y), row.flag, 16, bold=True, limit=cols["unit"] - 6)
            if row.unit:
                put(d, (cols["unit"], y), row.unit, 15, limit=cols["range"] - 8)
            size = 14 if len(row.range_lines) == 1 else 13
            for j, line in enumerate(row.range_lines):
                put(d, (cols["range"], y + j * TIER_LINE_H), line, size)
            if row.key:
                results_at.append((cols["result"], y))
            y += height
    if y > TABLE_BOTTOM:
        raise ValueError(f"case {case['i']}: the table runs off the page")
    return results_at, y


def render_report(case: dict, rng: random.Random) -> Image.Image:
    page = Image.new("RGBA", (PAGE_W, PAGE_H), (255, 255, 255, 255))
    d = ImageDraw.Draw(page)
    HEADERS[case["layout"]](d, case)
    results_at, end = draw_table(d, case)
    flagged = any(r.flag for _, _, rows in case["panels"] for r in rows)
    if case["layout"] == "hospital" and flagged:
        put(d, (50, end + 6), "* Outside the normal range", 13)
    centred(d, end + 34, "*** End of Report ***", 14)
    put(d, (PAGE_W - 330, PAGE_H - 140), "Dr. R. Iyer, MD (Pathology)", 15)
    put(d, (PAGE_W - 330, PAGE_H - 118), "Consultant Pathologist", 14)
    put(d, (50, PAGE_H - 40), "Synthetic sample for testing - not a real report", 13)
    if case["special"] == "handwritten_note":
        # Someone at home circled a result and wrote a note. The printed values
        # stay the gold label.
        x, y = rng.choice(results_at)
        d.ellipse((x - 12, y - 8, x + 80, y + 28), outline=PEN, width=3)
        rx.draw_text(page, (60, PAGE_H - 150), case["note"], 24, True, rng)
    return page


MEDICINE_LINES = ["Tab. Metformin 500 mg   1-0-1   x 1 month", "Tab. Amlodipine 5 mg   1-0-0",
                  "Tab. Atorvastatin 10 mg   0-0-1", "Tab. Telmisartan 40 mg   1-0-0",
                  "Tab. Pantoprazole 40 mg   1-0-0   before food"]


def render_other(case: dict, rng: random.Random) -> Image.Image:
    """A document that isn't a lab report, even where it mentions a value."""
    kind = case["document"]
    name, age, sex = case["patient"]
    page = Image.new("RGBA", (PAGE_W, PAGE_H), (252, 252, 247, 255))
    d = ImageDraw.Draw(page)
    if kind == "prescription":
        put(d, (50, 40), rng.choice(rx.CLINICS), 34, bold=True)
        put(d, (50, 90), rng.choice(rx.DOCTORS), 18)
        d.line((40, 125, PAGE_W - 40, 125), fill=INK, width=2)
        rx.draw_text(page, (50, 150), f"Name: {name}, {age}/{sex}", 22, True, rng)
        put(d, (50, 210), "Rx", 34, bold=True)
        for k, line in enumerate(rng.sample(MEDICINE_LINES, 3)):
            rx.draw_text(page, (70, 280 + 64 * k), f"{k + 1}. {line}", 24, True, rng)
        rx.draw_text(page, (PAGE_W - 330, PAGE_H - 160), "Signature: ________", 20, True, rng)
    elif kind == "bill":
        put(d, (50, 40), rng.choice(["Jan Seva Medical Store", "New Life Pharmacy"]), 34,
            bold=True)
        put(d, (50, 90), f"GSTIN: SYNTHETIC · Bill No. {rng.randint(1000, 9999)}", 18)
        put(d, (50, 120), f"Patient: {name}", 20)
        d.line((40, 160, PAGE_W - 40, 160), fill=INK, width=2)
        cols = [50, 90, 470, 590, 690]
        for x, head in zip(cols, ["#", "Item", "Batch", "Qty", "Amount"], strict=True):
            put(d, (x, 172), head, 19, bold=True)
        items = rng.sample(["TAB METFORMIN 500MG", "TAB AMLODIPINE 5MG", "TAB ATORVASTATIN 10MG",
                            "TAB TELMISARTAN 40MG", "CAP OMEPRAZOLE 20MG"], 3)
        y = 215
        for n, item in enumerate(items, 1):
            row = [str(n), item, f"B{rng.randint(100, 999)}", f"{rng.randint(1, 3)}x10",
                   f"{rng.randint(40, 400)}.00"]
            for x, cell in zip(cols, row, strict=True):
                put(d, (x, y), cell, 17)
            y += 40
        d.line((40, y + 10, PAGE_W - 40, y + 10), fill=INK, width=1)
    elif kind == "discharge":
        put(d, (50, 40), "Sevadham District Hospital", 32, bold=True)
        put(d, (50, 92), "DISCHARGE SUMMARY", 22, bold=True)
        d.line((40, 128, PAGE_W - 40, 128), fill=INK, width=2)
        admitted = date(2026, 11, rng.randint(1, 20))
        lines = [
            f"Name: {name}    Age/Sex: {age}/{sex}",
            f"Admitted: {date_text(admitted, 'slash')}    Discharged: "
            f"{date_text(admitted + timedelta(days=3), 'slash')}",
            "",
            "Diagnosis: type 2 diabetes mellitus, hypertension.",
            "Presenting complaints: giddiness and weakness for 2 days.",
            f"On admission: BP 150/90 mmHg, pulse 92/min, RBS {rng.randint(220, 320)} mg/dL.",
            "Course in hospital: treated with insulin and oral medicines;",
            "sugar controlled before discharge.",
            "Advice: continue the medicines as prescribed, diet control,",
            "review in the OPD after 2 weeks.",
        ]
        for k, line in enumerate(lines):
            if line:
                put(d, (50, 160 + 40 * k), line, 18)
    else:  # ecg
        put(d, (50, 40), rng.choice(LABS["diagnostic"]), 30, bold=True)
        put(d, (50, 88), "ELECTROCARDIOGRAM (ECG) REPORT", 22, bold=True)
        d.line((40, 124, PAGE_W - 40, 124), fill=INK, width=2)
        put(d, (50, 150), f"Name: {name}    Age/Sex: {age}/{sex}", 18)
        put(d, (50, 182), f"Date: {date_text(date(2026, 11, rng.randint(1, 28)), 'slash')}", 18)
        # A strip of trace, so it looks like an ECG print-out.
        points, x = [], 60
        while x < PAGE_W - 60:
            points += [(x, 300), (x + 30, 300), (x + 38, 240), (x + 46, 330), (x + 54, 300)]
            x += 90
        d.line(points, fill=(200, 40, 40, 255), width=2)
        facts = [f"Heart rate: {rng.randint(64, 92)} bpm", "Rhythm: sinus rhythm",
                 "PR interval: 160 ms", "QRS duration: 90 ms", "QTc: 410 ms",
                 "Impression: within normal limits"]
        for k, line in enumerate(facts):
            put(d, (50, 380 + 38 * k), line, 18)
        put(d, (PAGE_W - 330, PAGE_H - 140), "Dr. K. Menon, DM (Cardiology)", 15)
    put(d, (50, PAGE_H - 40), "Synthetic sample for testing - not a real document", 13)
    return page


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def generate(out_dir: Path = OUT_DIR, n: int = N_CASES, seed: int = SEED) -> list[dict]:
    """Write images/ and cases.jsonl into out_dir; return the case records."""
    plan_rng = random.Random(seed)
    specials = SPECIALS[:]
    plan_rng.shuffle(specials)
    (out_dir / "images").mkdir(parents=True, exist_ok=True)

    seen: Counter[str] = Counter()
    records = []
    for i in range(n):
        rng = random.Random(seed * 1000 + i)
        special = specials[i]
        case = build_case(i, special, seen[special], rng)
        seen[special] += 1
        page = render_other(case, rng) if special == "not_lab_report" else render_report(
            case, rng)
        image = rx.make_messy(page, case["capture"], rng)
        name = f"lab-{i + 1:03d}.jpg"
        image.save(out_dir / "images" / name, "JPEG",
                   quality=rng.randint(40, 70) if case["capture"] != "scan" else 85)
        records.append({"id": f"lab-{i + 1:03d}", "image": f"images/{name}",
                        "tags": case["tags"], "gold": case["gold"]})

    with (out_dir / "cases.jsonl").open("w", encoding="utf8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records


if __name__ == "__main__":
    recs = generate()
    print(f"wrote {len(recs)} cases to {OUT_DIR}")
