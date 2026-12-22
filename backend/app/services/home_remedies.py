"""Home remedies for the parent's diagnoses (S18), checked against their own records.

Plain rules, no AI. For each remedy in remedy_list.py:

1. Is it for something the parent is diagnosed with? The family types the
   diagnoses by hand (S15), so CONDITIONS holds the usual ways to write each one.
2. Does a current medicine, another diagnosis or a recorded allergy speak
   against it? Then it's "ask" or "avoid", and the screen says because of what.

What it can't do: it knows only the groups below. A medicine or diagnosis it
doesn't know is listed on the screen, never passed over as if it were safe.
"""

import re
from dataclasses import dataclass
from datetime import date

from app.services.prescription_check import DrugFamily, in_family
from app.services.remedy_list import (
    AHA_FLUIDS,
    NHS_ANAEMIA,
    NHS_BP,
    NHS_CONSTIPATION,
    NHS_COUGH,
    NHS_DIABETES,
    NHS_HEARTBURN,
    NHS_KIDNEY,
    NIH_ASHWAGANDHA,
    READ_ON,
    REMEDIES,
    Remedy,
    Source,
)

# --- Diagnoses ------------------------------------------------------------------


@dataclass(frozen=True)
class Condition:
    words: tuple[str, ...]  # any of these phrases in the diagnosis...
    unless: tuple[str, ...] = ()  # ...but none of these: a different illness
    see_doctor: str | None = None  # when home care isn't enough
    source: Source | None = None


CONDITIONS: dict[str, Condition] = {
    "diabetes": Condition(
        ("diabetes", "diabetic", "sugar", "madhumeh"),
        ("type 1", "insipidus", "low"),
        "Vomiting, diarrhoea or a very high temperature while taking a diabetes medicine.",
        NHS_DIABETES),
    "bp": Condition(
        ("high blood pressure", "blood pressure", "bp", "hypertension"),
        ("low", "pulmonary", "portal"),  # low BP needs the opposite advice
        "Frequent headaches, blurred vision, or chest pain that comes and goes. For chest pain "
        "that doesn't go away, call 112.",
        NHS_BP),
    "cholesterol": Condition(
        ("cholesterol", "hyperlipidemia", "hyperlipidaemia", "dyslipidemia", "dyslipidaemia")),
    "acidity": Condition(
        ("acidity", "hyperacidity", "acid reflux", "reflux", "heartburn", "gerd", "gord"),
        see_doctor="Heartburn most days, food getting stuck in the throat, being sick often, or "
                   "losing weight for no reason.",
        source=NHS_HEARTBURN),
    "constipation": Condition(
        ("constipation", "kabz"),
        see_doctor="Blood in the poo, or constipation that keeps coming back or doesn't get "
                   "better with treatment.",
        source=NHS_CONSTIPATION),
    "joints": Condition(
        ("osteoarthritis", "arthritis", "joint pain", "knee pain"),
        ("rheumatoid", "psoriatic", "septic", "gout", "gouty")),
    "anaemia": Condition(
        ("anaemia", "anemia", "iron deficiency", "low haemoglobin", "low hemoglobin"),
        ("sickle", "aplastic", "pernicious", "b12", "folate", "haemolytic", "hemolytic"),
        "For the cause: low iron can come from bleeding in the stomach or bowel.",
        NHS_ANAEMIA),
    "thyroid": Condition(  # underactive, the kind levothyroxine treats
        ("thyroid", "hypothyroid", "hypothyroidism"),
        ("overactive", "cancer", "nodule", "nodules")),
    "cough": Condition(
        ("cough", "sore throat", "khansi"),
        ("whooping",),
        "A cough for more than 3 weeks, or any cough with diabetes. Get help at once for trouble "
        "breathing or coughing up blood.",
        NHS_COUGH),
    # No remedies of their own: these only turn others into "ask" or "avoid".
    "kidney": Condition(
        ("kidney", "ckd", "renal", "nephropathy"),
        ("stone", "stones"),
        "Before any change in food, and before any herb or supplement.",
        NHS_KIDNEY),
    "heart failure": Condition(
        ("heart failure", "chf"),
        see_doctor="For how much to drink in a day, and which exercise is safe.",
        source=AHA_FLUIDS),
    "liver": Condition(
        ("liver", "cirrhosis", "hepatitis"),
        see_doctor="Before any herb or supplement: a few have been linked to liver injury.",
        source=NIH_ASHWAGANDHA),
    "overactive thyroid": Condition(
        ("overactive thyroid", "hyperthyroid", "hyperthyroidism", "thyrotoxicosis", "graves")),
    "swallowing": Condition(
        ("dysphagia", "difficulty swallowing", "trouble swallowing", "swallowing")),
    "blocked bowel": Condition(
        ("bowel obstruction", "intestinal obstruction", "blocked bowel")),
}


def has_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    """Whole words only, so "BP" never matches "BPH" (an enlarged prostate)."""
    words = f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "
    return any(f" {phrase} " in words for phrase in phrases)


def conditions_in(diagnosis: str) -> list[str]:
    """The groups a typed diagnosis belongs to: "Diabetes and high BP" -> diabetes, bp."""
    return [name for name, c in CONDITIONS.items()
            if has_phrase(diagnosis, c.words) and not has_phrase(diagnosis, c.unless)]


# --- Medicines --------------------------------------------------------------------

_INSULIN_BRANDS = ("lantus", "mixtard", "novomix", "humalog", "huminsulin")

# Members are from the WHO ATC index (atcddd.fhi.no, read 22 Dec 2026): diabetes
# A10, blood thinners B01A, thyroid H03AA, codeine and morphine N02A; blood
# pressure medicines by the ending their names share (-pril, -sartan, -dipine, -olol).
# Brands are a short list of common Indian ones, added by hand and NOT complete.
# in_family() also reads combinations: "Telmisartan + Amlodipine".
MEDICINE_GROUPS: dict[str, DrugFamily] = {
    "diabetes medicines": DrugFamily(
        "diabetes medicines", (),
        ("metformin", "glimepiride", "gliclazide", "glipizide", "glibenclamide", "gliquidone",
         "gliptin", "gliflozin", "glitazone", "glutide", "tirzepatide", "exenatide", "insulin",
         "repaglinide", "nateglinide", "acarbose", "voglibose", "miglitol"),
        brands=("glycomet", "amaryl", "januvia", "janumet", "galvus", "jardiance", "forxiga",
                *_INSULIN_BRANDS)),
    "insulin": DrugFamily("insulin", (), ("insulin",), brands=_INSULIN_BRANDS),
    "medicines that can drop sugar": DrugFamily(  # insulin and the sulfonylureas (A10BB)
        "medicines that can drop sugar", (),
        ("insulin", "glimepiride", "gliclazide", "glipizide", "glibenclamide", "gliquidone"),
        brands=("amaryl", *_INSULIN_BRANDS)),
    "blood pressure medicines": DrugFamily(
        "blood pressure medicines", (),
        ("pril", "sartan", "dipine", "olol", "alol", "carvedilol", "prazosin", "clonidine",
         "methyldopa", "thiazide", "chlorthalidone", "indapamide", "spironolactone",
         "furosemide", "torsemide", "torasemide"),
        brands=("telma", "stamlo", "cardace", "concor", "lasix", "aldactone")),
    "medicines that raise potassium": DrugFamily(
        "medicines that raise potassium", (),
        ("pril", "sartan", "spironolactone", "eplerenone", "triamterene", "amiloride"),
        brands=("telma", "cardace", "aldactone")),
    "blood thinners": DrugFamily(
        "blood thinners", (),
        ("aspirin", "acetylsalicylic", "grel", "warfarin", "acenocoumarol", "nicoumalone",
         "phenindione", "xaban", "gatran", "parin", "dipyridamole", "cilostazol", "ticlopidine"),
        brands=("ecosprin", "disprin", "clopilet", "deplatt", "brilinta", "eliquis", "xarelto",
                "pradaxa", "acitrom", "warf")),
    "warfarin": DrugFamily(  # and the others that vitamin K works against
        "warfarin", (), ("warfarin", "acenocoumarol", "nicoumalone", "phenindione"),
        brands=("acitrom", "warf")),
    "thyroid tablets": DrugFamily(
        "thyroid tablets", (), ("thyroxine", "liothyronine"),
        brands=("thyronorm", "eltroxin", "thyrox")),
    "strong painkillers": DrugFamily("strong painkillers", (), ("codeine", "morphine")),
}


# --- The check ----------------------------------------------------------------------


@dataclass(frozen=True)
class Note:
    """Why this remedy isn't simply fine for this parent."""

    because: str  # as it stands in the records: "Glimepiride", "High blood pressure"
    reason: str
    level: str  # tip | ask | avoid
    source: Source | None  # None for a recorded allergy: the family wrote it


@dataclass(frozen=True)
class Suggestion:
    remedy: Remedy
    helps: list[str]  # the parent's diagnoses it's for, as the family wrote them
    status: str  # good | weak | ask | avoid
    notes: list[Note]


@dataclass(frozen=True)
class SeeDoctor:
    condition: str
    when: str
    source: Source


@dataclass(frozen=True)
class Report:
    suggestions: list[Suggestion]
    see_doctor: list[SeeDoctor]
    no_remedies_for: list[str]  # diagnoses the list has nothing for
    medicines_without_rules: list[str]  # medicines no group knows
    pages_read_on: date = READ_ON


def found_in_records(because: tuple[str, ...], conditions: list[str],
                     medicines: list[str]) -> list[str]:
    """What the records hold from these groups. The first group with a match is enough:
    "High blood pressure" and the tablet for it are one reason, not two."""
    for group in because:
        if group in MEDICINE_GROUPS:
            found = [m for m in medicines if in_family(m, MEDICINE_GROUPS[group])]
        else:
            found = [c for c in conditions if group in conditions_in(c)]
        if found:
            return found
    return []


def check(remedy: Remedy, conditions: list[str], medicines: list[str],
          allergies: list[str]) -> Suggestion:
    helps = [c for c in conditions if set(conditions_in(c)) & set(remedy.conditions)]
    notes = [Note(" and ".join(found), caution.reason, caution.level, caution.source)
             for caution in remedy.cautions
             if (found := found_in_records(caution.because, conditions, medicines))]
    notes += [Note(allergy, "it's recorded as an allergy, so leave this out.", "avoid", None)
              for allergy in allergies if has_phrase(allergy, remedy.foods)]

    # The strictest answer wins, and a popular remedy is never "good to do".
    levels = {note.level for note in notes}
    if "avoid" in levels:
        status = "avoid"
    elif "ask" in levels or remedy.ask_first:
        status = "ask"
    else:
        status = "weak" if remedy.popular else "good"
    return Suggestion(remedy, helps, status, notes)


ORDER = ["good", "avoid", "ask", "weak"]


def report(conditions: list[str], medicines: list[str], allergies: list[str]) -> Report:
    """Everything the screen shows, from the parent's current records."""
    checked = [check(r, conditions, medicines, allergies) for r in REMEDIES]
    # Remedies for a diagnosis, plus popular ones that are risky for this parent
    # whatever they'd take them for (mulethi for a cough, with high blood pressure).
    shown = [s for s in checked if s.helps or (s.remedy.popular and s.notes)]
    # Good ones first, and among those the ones that help most diagnoses at once.
    shown.sort(key=lambda s: (ORDER.index(s.status), -len(s.helps)))

    helped = {c for s in shown for c in s.helps}
    return Report(
        suggestions=shown,
        see_doctor=[SeeDoctor(c, CONDITIONS[name].see_doctor, CONDITIONS[name].source)
                    for c in conditions for name in conditions_in(c)
                    if CONDITIONS[name].see_doctor],
        no_remedies_for=[c for c in conditions if c not in helped],
        medicines_without_rules=[m for m in medicines
                                 if not any(in_family(m, g) for g in MEDICINE_GROUPS.values())],
    )
