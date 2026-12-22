"""The prescription safety check (S17): what the earner should know before approving.

Two questions, both answered by plain rules (no AI, no guessing):

1. What changed? Each medicine the parent takes now is compared with the new
   prescription: the same, changed, or missing from it. Approving only adds
   medicines, so the earner chooses which old ones to stop.
2. Is there a recorded allergy to it? A medicine is matched with the family's
   recorded allergies by name, and by drug family ("Penicillin" -> amoxicillin).

What it can't do: it only knows the four families below and a few brand names,
and it doesn't compare one family with another (a penicillin allergy says
nothing here about cephalosporins). "No match" never means "safe", and the
screen says so.
"""

import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import HistoryEntry, HistoryKind, Medicine

# --- Names --------------------------------------------------------------------

# Words that say what a medicine looks like, not which medicine it is.
FORM_WORDS = {"tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "capsules", "syp",
              "syrup", "inj", "injection", "drops", "drop", "gel", "cream", "ointment", "mg",
              "mcg", "ml", "iu", "gm", "od", "bd", "tds", "sos", "and", "with", "plus"}


def spelling(text: str) -> str:
    """One spelling for the usual variants: amoxycillin/amoxicillin, cephalexin/cefalexin."""
    return text.lower().replace("ph", "f").replace("y", "i").replace("th", "t")


def name_words(name: str) -> frozenset[str]:
    """The words that identify a medicine: "Tab. Glimepiride 2mg" -> {"glimepiride"}."""
    words = re.findall(r"[a-z0-9]+", name.lower())
    return frozenset(spelling(w) for w in words if w not in FORM_WORDS and not w[0].isdigit())


def same_name(a: str, b: str) -> bool:
    return bool(name_words(a)) and name_words(a) == name_words(b)


def overlaps(a: str, b: str) -> bool:
    """The same medicine, or one inside a combination: Telmisartan / Telmisartan + Amlodipine."""
    x, y = name_words(a), name_words(b)
    return bool(x and y) and (x <= y or y <= x)


# --- What changed -------------------------------------------------------------

@dataclass
class CurrentMedicine:
    """One medicine the parent takes now, next to the new prescription."""

    medicine: Medicine
    status: str  # same | changed | missing
    matched: str | None = None  # the name on the new prescription
    changes: list[str] = field(default_factory=list)


def current_medicines(db: Session, parent_id, today) -> list[Medicine]:
    """Not stopped, and the course isn't over."""
    rows = db.scalars(select(Medicine).where(Medicine.parent_id == parent_id,
                                             Medicine.active.is_(True))
                      .options(selectinload(Medicine.schedules))
                      .order_by(Medicine.created_at)).all()
    return [m for m in rows if m.end_date is None or m.end_date >= today]


def list_changes(old: Medicine, new) -> list[str]:
    """`new` is a medicine as the earner has it on the review screen (schemas.CheckMedicine)."""
    changes = []

    def compare(label: str, before: str, after: str) -> None:
        if before.replace(" ", "").lower() != after.replace(" ", "").lower():
            changes.append(f"{label}: {before} → {after}")

    def dose(units) -> str:
        return "not recorded" if units is None else f"{float(units):g}"

    if not same_name(old.name, new.name):
        changes.append(f"name: {old.name} → {new.name}")
    compare("strength", old.strength or "not recorded", new.strength or "not recorded")
    compare("dose", dose(old.units_per_dose), dose(new.units_per_dose))
    compare("how often", str(old.frequency).replace("_", " "),
            (new.frequency or "not chosen").replace("_", " "))
    # In the order of the day, so "night, morning" isn't a change.
    order = ["morning", "afternoon", "night"]
    compare("times", ", ".join(sorted({s.slot for s in old.schedules}, key=order.index)) or "none",
            ", ".join(sorted(new.timings, key=order.index)) or "none")
    return changes


def compare(current: list[Medicine], new_medicines: list) -> list[CurrentMedicine]:
    result = []
    for old in current:
        matches = [n for n in new_medicines if overlaps(old.name, n.name)]
        # The exact name wins over a combination that contains it.
        matches.sort(key=lambda n: not same_name(old.name, n.name))
        if not matches:
            result.append(CurrentMedicine(old, "missing"))
            continue
        changes = list_changes(old, matches[0])
        result.append(CurrentMedicine(old, "changed" if changes else "same",
                                      matches[0].name, changes))
    return result


# --- Allergies ----------------------------------------------------------------

@dataclass(frozen=True)
class DrugFamily:
    name: str
    allergy_words: tuple[str, ...]  # how a family writes the allergy down
    parts: tuple[str, ...]  # any of these inside a word of the medicine's name
    starts: tuple[str, ...] = ()  # or a word starting with one of these
    brands: tuple[str, ...] = ()  # or exactly one of these words


# Members are from the WHO ATC index (atcddd.fhi.no, read 22 Dec 2026):
#   penicillins J01CA, J01CE, J01CF, J01CR; cephalosporins J01DB, J01DC, J01DD;
#   sulfonamide antibiotics J01EC, J01EE; pain relievers M01AB, M01AC, M01AE,
#   M01AG and aspirin (acetylsalicylic acid) N02BA01.
# Brands are a short list of common Indian ones, added by hand and NOT complete.
FAMILIES = (
    DrugFamily("penicillin antibiotics", ("penicillin", "penicillins"),
               ("cillin", "mecillinam", "amoxiclav"), brands=("augmentin", "clavam")),
    DrugFamily("cephalosporin antibiotics", ("cephalosporin", "cephalosporins"),
               ("loracarbef", "flomoxef", "latamoxef"), starts=("cef",),
               brands=("taxim", "zifi", "monocef")),
    DrugFamily("sulfa antibiotics", ("sulfa", "sulpha", "sulfonamide", "sulfonamides"),
               ("sulfamethoxazole", "sulfadiazine", "sulfamoxole", "sulfametrole",
                "sulfadimidine", "sulfamerazine", "trimoxazole"),
               brands=("septran", "bactrim")),
    DrugFamily("pain relievers of the aspirin and ibuprofen kind (NSAIDs)",
               ("nsaid", "nsaids", "painkiller", "painkillers"),
               ("aspirin", "acetylsalicylic", "indometacin", "sulindac", "tolmetin", "diclofenac",
                "aceclofenac", "etodolac", "acemetacin", "ketorolac", "piroxicam", "tenoxicam",
                "lornoxicam", "meloxicam", "ibuprofen", "naproxen", "ketoprofen", "fenoprofen",
                "flurbiprofen", "oxaprozin", "loxoprofen", "mefenamic", "tolfenamic",
                "flufenamic"),
               brands=("ecosprin", "disprin", "brufen", "combiflam", "voveran")),
)

# Words in an allergy's title that don't name a medicine.
ALLERGY_FILLER = {"allergy", "allergic", "allergies", "drug", "drugs", "medicine", "medicines",
                  "acid", "sodium", "calcium", "vitamin", "antibiotic", "antibiotics", "from"}


@dataclass(frozen=True)
class AllergyWarning:
    medicine: str
    allergy: str
    reason: str


def in_family(text: str, family: DrugFamily) -> bool:
    words = {spelling(w) for w in re.findall(r"[a-z]+", text.lower())}
    return any(spelling(part) in word for part in family.parts for word in words) \
        or any(word.startswith(start) for start in family.starts for word in words) \
        or any(spelling(brand) in words for brand in family.brands)


def allergy_reason(allergy: str, medicine: str) -> str | None:
    """Why this medicine matches this recorded allergy, or None."""
    filler = {spelling(w) for w in ALLERGY_FILLER}
    named = {w for w in name_words(allergy) - filler if len(w) >= 4}
    if named & name_words(medicine):
        return f"{medicine} is recorded as an allergy"
    allergy_words = {spelling(w) for w in re.findall(r"[a-z]+", allergy.lower())}
    for family in FAMILIES:
        about_family = (allergy_words & {spelling(w) for w in family.allergy_words}
                        or in_family(allergy, family))
        if about_family and in_family(medicine, family):
            return f"{medicine} and {allergy} are both {family.name}"
    return None


def recorded_allergies(db: Session, parent_id) -> list[str]:
    """Allergies in the medical history (S15) that haven't ended."""
    return list(db.scalars(select(HistoryEntry.title).where(
        HistoryEntry.parent_id == parent_id, HistoryEntry.kind == HistoryKind.allergy,
        HistoryEntry.until.is_(None)).order_by(HistoryEntry.created_at)))


def allergy_warnings(allergies: list[str], medicines: list[str]) -> list[AllergyWarning]:
    return [AllergyWarning(medicine, allergy, reason)
            for medicine in medicines for allergy in allergies
            if (reason := allergy_reason(allergy, medicine))]
