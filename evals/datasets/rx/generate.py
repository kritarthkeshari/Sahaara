"""Generate the synthetic prescription dataset for eval E1.

Run inside Docker (fonts and Pillow are in the dev image):

    docker compose run --rm --no-deps api python -m evals.datasets.rx.generate

How it works, and why the labels can be trusted:
  1. For each case, pick a structured list of medicines (the *gold label*).
  2. Write each medicine the way Indian prescriptions really do: abbreviations
     (OD, BD, TDS, HS, SOS, 1-0-1, ½ tab), Hindi or Roman-Hindi instructions,
     durations like "x 1 month".
  3. Draw it as a printed slip, a handwriting-style slip or a pharmacy bill, then
     add real-world mess: phone-photo tilt and perspective, shadows, blur, JPEG
     noise, crossed-out lines, two patients on one page.
The gold label is the structured list from step 1, so nothing is labelled by hand
after looking at the image.

Everything here is fictional: clinic names, doctors and patients are made up,
and every image carries a small "synthetic sample" note.

The same seed always produces the same cases (checked by a test).
"""

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SEED = 2026
N_CASES = 60
OUT_DIR = Path(__file__).parent
PAGE_W, PAGE_H = 850, 1200

FONT_DIR = Path("/usr/share/fonts/truetype")
LATIN = FONT_DIR / "dejavu" / "DejaVuSans.ttf"
LATIN_BOLD = FONT_DIR / "dejavu" / "DejaVuSans-Bold.ttf"
SERIF = FONT_DIR / "dejavu" / "DejaVuSerif.ttf"
MONO = FONT_DIR / "dejavu" / "DejaVuSansMono.ttf"
DEVANAGARI = FONT_DIR / "lohit-devanagari" / "Lohit-Devanagari.ttf"

MORNING, AFTERNOON, NIGHT = "morning", "afternoon", "night"
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

# name, strengths, form, schedules a doctor might plausibly write for it
MEDICINES = [
    ("Amlodipine", ["5 mg", "10 mg"], "tablet", [[MORNING], [NIGHT]]),
    ("Telmisartan", ["40 mg"], "tablet", [[MORNING]]),
    ("Losartan", ["50 mg"], "tablet", [[MORNING], [MORNING, NIGHT]]),
    ("Metoprolol", ["25 mg", "50 mg"], "tablet", [[MORNING], [MORNING, NIGHT]]),
    ("Metformin", ["500 mg", "1000 mg"], "tablet", [[MORNING, NIGHT], [MORNING, AFTERNOON, NIGHT]]),
    ("Glimepiride", ["1 mg", "2 mg"], "tablet", [[MORNING]]),
    ("Vildagliptin", ["50 mg"], "tablet", [[MORNING, NIGHT]]),
    ("Atorvastatin", ["10 mg", "20 mg"], "tablet", [[NIGHT]]),
    ("Aspirin", ["75 mg"], "tablet", [[AFTERNOON], [MORNING]]),
    ("Clopidogrel", ["75 mg"], "tablet", [[AFTERNOON], [MORNING]]),
    ("Levothyroxine", ["50 mcg", "75 mcg"], "tablet", [[MORNING]]),
    ("Pantoprazole", ["40 mg"], "tablet", [[MORNING], [MORNING, NIGHT]]),
    ("Omeprazole", ["20 mg"], "capsule", [[MORNING], [MORNING, NIGHT]]),
    ("Methylcobalamin", ["1500 mcg"], "tablet", [[MORNING], [AFTERNOON]]),
    ("Calcium + Vitamin D3", ["500 mg"], "tablet", [[AFTERNOON], [MORNING, NIGHT]]),
    ("Cetirizine", ["10 mg"], "tablet", [[NIGHT]]),
    ("Aceclofenac", ["100 mg"], "tablet", [[MORNING, NIGHT]]),
]
AS_NEEDED = [
    ("Paracetamol", ["500 mg", "650 mg"], "tablet", ["fever", "pain"]),
    ("Ondansetron", ["4 mg"], "tablet", ["vomiting", "nausea"]),
    ("Aceclofenac", ["100 mg"], "tablet", ["pain"]),
]
WEEKLY = ("Cholecalciferol", ["60000 IU"], "capsule")
TOPICAL = [
    ("Diclofenac gel", ["1%"], "gel"),
    ("Carboxymethylcellulose eye drops", ["0.5%"], "drops"),
]

CLINICS = ["Shanti Clinic", "City Care Polyclinic", "Arogya Health Centre", "Sai Family Clinic"]
DOCTORS = ["Dr. A. Mehta, MBBS, MD (Medicine)", "Dr. S. Rao, MBBS, DNB",
           "Dr. P. Gupta, MBBS, MD", "Dr. N. Khan, MBBS"]
PATIENTS = ["Sunita Devi, 64/F", "Ramesh Prasad, 68/M", "Kamla Singh, 71/F",
            "Mohan Lal, 66/M", "Asha Verma, 59/F", "Vinod Kumar, 73/M"]


@dataclass
class Med:
    """One medicine: the gold label, plus how it gets written on the page."""

    name: str
    strength: str | None
    form: str
    units_per_dose: float | None
    frequency: str | None  # daily | weekly | as_needed | None (not written)
    timings: list[str] = field(default_factory=list)
    days_of_week: list[str] = field(default_factory=list)
    duration_days: int | None = None
    instructions: str | None = None

    def gold(self) -> dict:
        return {
            "name": self.name, "strength": self.strength, "form": self.form,
            "units_per_dose": self.units_per_dose, "frequency": self.frequency,
            "timings": self.timings, "days_of_week": self.days_of_week,
            "duration_days": self.duration_days, "instructions": self.instructions,
        }


# ----------------------------------------------------------------------------
# 1. Pick the medicines (the gold label)
# ----------------------------------------------------------------------------

def pick_duration(rng: random.Random) -> int | None:
    return rng.choice([5, 7, 14, 30, 30, 30, None, None])


def daily_med(rng: random.Random, used: set[str], units: float | None = 1) -> Med:
    choices = [m for m in MEDICINES if m[0] not in used]
    name, strengths, form, schedules = rng.choice(choices)
    used.add(name)
    return Med(name, rng.choice(strengths), form, units, "daily",
               timings=list(rng.choice(schedules)), duration_days=pick_duration(rng),
               instructions=rng.choice(["after food", "before food", None, None]))


def as_needed_med(rng: random.Random, used: set[str]) -> Med:
    name, strengths, form, reasons = rng.choice([m for m in AS_NEEDED if m[0] not in used])
    used.add(name)
    return Med(name, rng.choice(strengths), form, 1, "as_needed",
               duration_days=rng.choice([5, None]), instructions=f"if {rng.choice(reasons)}")


def weekly_med(rng: random.Random, used: set[str]) -> Med:
    name, strengths, form = WEEKLY
    used.add(name)
    return Med(name, strengths[0], form, 1, "weekly", timings=[MORNING],
               days_of_week=[rng.choice(WEEKDAYS)], duration_days=rng.choice([56, None]),
               instructions="after breakfast")


def topical_med(rng: random.Random, used: set[str]) -> Med:
    name, strengths, form = rng.choice(TOPICAL)
    used.add(name)
    units = None if form == "gel" else 1  # gels say "apply", drops say "1 drop"
    return Med(name, strengths[0], form, units, "daily",
               timings=rng.choice([[MORNING, NIGHT], [MORNING, AFTERNOON, NIGHT]]),
               duration_days=rng.choice([14, 30, None]),
               instructions="apply locally" if form == "gel" else "both eyes")


# Each case gets exactly one "special" feature, spread evenly over the dataset.
SPECIALS = (
    ["as_needed"] * 8 + ["weekly"] * 6 + ["topical"] * 5 + ["half_tab"] * 5
    + ["missing_timing"] * 4 + ["crossed_out"] * 4 + ["hindi"] * 6
    + ["pharmacy_bill"] * 5 + ["two_patients"] * 3 + ["plain"] * 14
)
assert len(SPECIALS) == N_CASES


def build_case(i: int, special: str, rng: random.Random) -> dict:
    used: set[str] = set()
    meds = [daily_med(rng, used) for _ in range(rng.randint(1, 3))]
    crossed: Med | None = None
    patients = [rng.choice(PATIENTS)]

    if special == "as_needed":
        meds.append(as_needed_med(rng, used))
    elif special == "weekly":
        meds.append(weekly_med(rng, used))
    elif special == "topical":
        meds.append(topical_med(rng, used))
    elif special == "half_tab":
        meds[0].units_per_dose = 0.5
    elif special == "missing_timing":
        # Doctor wrote only the name and strength: nothing about how to take it.
        gap = daily_med(rng, used, units=None)
        gap.frequency, gap.timings, gap.instructions = None, [], None
        meds.append(gap)
    elif special == "crossed_out":
        crossed = daily_med(rng, used)  # drawn, struck through, NOT in the gold label
    elif special == "pharmacy_bill":
        # A bill lists what was bought, never how to take it.
        for m in meds:
            m.units_per_dose, m.frequency, m.timings = None, None, []
            m.duration_days, m.instructions = None, None
    elif special == "two_patients":
        patients = rng.sample(PATIENTS, 2)
        meds.append(daily_med(rng, used))

    if special == "two_patients":
        split = rng.randint(1, len(meds) - 1)
        groups = [meds[:split], meds[split:]]
    else:
        groups = [meds]

    style = "printed" if special == "pharmacy_bill" else rng.choice(
        ["printed", "handwritten", "handwritten"])
    capture = rng.choice(["scan", "phone_photo", "phone_photo", "low_quality"])
    return {
        "i": i, "special": special, "style": style, "capture": capture,
        "hindi": special == "hindi" or rng.random() < 0.15,
        "patients": patients, "groups": groups, "crossed": crossed,
    }


# ----------------------------------------------------------------------------
# 2. Write each medicine the way prescriptions really do
# ----------------------------------------------------------------------------

UNIT_TEXT = {1: "1", 0.5: "½", 2: "2"}
FORM_PREFIX = {"tablet": ["Tab.", "Tab", "T."], "capsule": ["Cap.", "Cap"],
               "gel": [""], "drops": [""]}


def dose_pattern(units: float, timings: list[str]) -> str:
    """The Indian 1-0-1 notation: morning-afternoon-night."""
    u = UNIT_TEXT[units]
    return "-".join(u if slot in timings else "0" for slot in (MORNING, AFTERNOON, NIGHT))


def timing_text(med: Med, rng: random.Random, hindi: bool) -> str:
    t = tuple(med.timings)
    if med.frequency == "as_needed":
        reason = (med.instructions or "").replace("if ", "")
        options = [f"SOS ({reason})", "SOS", f"PRN for {reason}", f"if needed for {reason}"]
        if hindi:
            options.append("ज़रूरत पड़ने पर")
        return rng.choice(options)
    if med.frequency == "weekly":
        day = med.days_of_week[0].capitalize()
        return rng.choice([f"once weekly – {day} morning", f"every {day} (morning)",
                           f"1 weekly, {day[:3]} AM"])
    if med.frequency is None:
        return ""
    if med.form == "gel":
        word = {(MORNING, NIGHT): ["BD", "twice daily"],
                (MORNING, AFTERNOON, NIGHT): ["TDS", "thrice daily"]}[t]
        return f"apply locally {rng.choice(word)}"
    if med.form == "drops":
        word = {(MORNING, NIGHT): "BD", (MORNING, AFTERNOON, NIGHT): "TDS"}[t]
        return f"1 drop both eyes {word}"

    u = med.units_per_dose
    words = {
        (MORNING,): ["OD (morning)", "once daily – morning", "1 in morning"],
        (NIGHT,): ["HS", "at bedtime", "OD at night"],
        (AFTERNOON,): ["OD after lunch", "once daily – afternoon"],
        (MORNING, NIGHT): ["BD", "twice daily", "morning & night"],
        (MORNING, AFTERNOON): ["morning & afternoon"],
        (MORNING, AFTERNOON, NIGHT): ["TDS", "thrice daily"],
    }
    hindi_words = {
        (MORNING,): "सुबह", (NIGHT,): "रात को", (AFTERNOON,): "दोपहर",
        (MORNING, NIGHT): "सुबह-रात", (MORNING, AFTERNOON): "सुबह-दोपहर",
        (MORNING, AFTERNOON, NIGHT): "सुबह, दोपहर, रात",
    }
    roll = rng.random()
    if roll < 0.4:
        return dose_pattern(u, med.timings)  # "1-0-1", "½-0-0"
    amount = {1: "1 tab", 0.5: "½ tab", 2: "2 tabs"}[u]
    if med.form == "capsule":
        amount = amount.replace("tabs", "caps").replace("tab", "cap")
    if hindi and roll < 0.8:
        return f"{UNIT_TEXT[u]} गोली {hindi_words[t]}"
    return f"{amount} {rng.choice(words[t])}" if u != 1 or rng.random() < 0.5 else rng.choice(
        words[t])


def duration_text(days: int | None, rng: random.Random, hindi: bool) -> str:
    if days is None:
        return rng.choice(["", "", "continue"])
    if hindi and rng.random() < 0.5:
        return f"{days} दिन"
    options = {5: ["x 5 days", "for 5 days"], 7: ["x 1 week", "x 7 days"],
               14: ["x 2 weeks", "x 14 days"], 30: ["x 1 month", "x 30 days", "x 1 mth"],
               56: ["x 8 weeks"]}
    return rng.choice(options[days])


def food_text(instr: str | None, rng: random.Random, hindi: bool) -> str:
    if instr == "after food":
        return rng.choice(["खाने के बाद"] if hindi else ["after food", "PC", "khane ke baad"])
    if instr == "before food":
        return rng.choice(["खाने से पहले"] if hindi else ["before food", "AC", "empty stomach"])
    return ""


def med_line(med: Med, rng: random.Random, hindi: bool, number: int) -> str:
    prefix = rng.choice(FORM_PREFIX[med.form])
    name = f"{prefix} {med.name}".strip()
    parts = [f"{number}. {name} {med.strength}", timing_text(med, rng, hindi),
             duration_text(med.duration_days, rng, hindi)]
    if med.frequency in ("daily", "weekly") and med.form in ("tablet", "capsule"):
        parts.append(food_text(med.instructions, rng, hindi))
    return "   ".join(p for p in parts if p)


# ----------------------------------------------------------------------------
# 3. Draw the page, then make it messy
# ----------------------------------------------------------------------------

def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def has_devanagari(text: str) -> bool:
    return any("ऀ" <= ch <= "ॿ" for ch in text)


def font_for(text: str, size: int, handwritten: bool, bold: bool = False):
    path = DEVANAGARI if has_devanagari(text) else (LATIN_BOLD if bold else (
        SERIF if handwritten else LATIN))
    return font(path, size)


def wrap(text: str, size: int, handwritten: bool, max_width: int) -> list[str]:
    """Split a medicine line at its gaps so every part fits on the page.

    Without this, the end of a long line (often the timing or duration) would be
    cut off, and the gold label would describe text that isn't visible.
    """
    lines, current = [], ""
    for part in text.split("   "):
        candidate = f"{current}   {part}" if current else part
        if current and font_for(candidate, size, handwritten).getlength(candidate) > max_width:
            lines.append(current)
            current = part
        else:
            current = candidate
    return [*lines, current]


def draw_text(page: Image.Image, xy: tuple[int, int], text: str, size: int,
              handwritten: bool, rng: random.Random, bold: bool = False) -> int:
    """Draw one line; return its width. Handwriting style: slanted, wobbly, ink blue."""
    f = font_for(text, size, handwritten, bold)
    left, top, right, bottom = f.getbbox(text)
    w, h = right - left + 20, bottom - top + 20
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ink = (25, 40, 120, 255) if handwritten else (20, 20, 20, 255)
    ImageDraw.Draw(layer).text((10 - left, 10 - top), text, font=f, fill=ink)
    x, y = xy
    # Every label must be visible: refuse to draw text that runs off the page.
    if x + right - left > PAGE_W - 25:
        raise ValueError(f"text runs off the page: {text!r}")
    if handwritten:
        shear = rng.uniform(0.15, 0.3)
        layer = layer.transform((w + int(h * shear), h), Image.Transform.AFFINE,
                                (1, shear, -h * shear, 0, 1, 0), Image.Resampling.BICUBIC)
        layer = layer.rotate(rng.uniform(-1.8, 1.8), expand=True,
                             resample=Image.Resampling.BICUBIC)
        x += rng.randint(-6, 6)
        y += rng.randint(-4, 4)
    page.alpha_composite(layer, (max(0, x), max(0, y)))
    return w


def render_prescription(case: dict, rng: random.Random) -> Image.Image:
    page = Image.new("RGBA", (PAGE_W, PAGE_H), (252, 252, 247, 255))
    d = ImageDraw.Draw(page)
    hw = case["style"] == "handwritten"
    clinic, doctor = rng.choice(CLINICS), rng.choice(DOCTORS)
    draw_text(page, (50, 40), clinic, 38, False, rng, bold=True)
    draw_text(page, (50, 92), doctor, 20, False, rng)
    draw_text(page, (50, 120), "Reg. No. SYN-0000 · Ph: (synthetic)", 16, False, rng)
    d.line((40, 155, PAGE_W - 40, 155), fill=(60, 60, 60, 255), width=2)

    y = 175
    number = 1
    for g, (patient, group) in enumerate(zip(case["patients"], case["groups"], strict=True)):
        if g > 0:
            y += 20
            d.line((40, y, PAGE_W - 40, y), fill=(120, 120, 120, 255), width=1)
            y += 20
            number = 1
        draw_text(page, (50, y), f"Name: {patient}", 22, hw, rng)
        draw_text(page, (560, y), f"Date: {rng.randint(1, 28):02d}/11/2026", 20, hw, rng)
        y += 50
        draw_text(page, (50, y), "Rx", 34, False, rng, bold=True)
        y += 55
        lines = list(group)
        if case["crossed"] is not None and g == 0:
            lines.insert(rng.randint(0, len(lines)), case["crossed"])
        for med in lines:
            text = med_line(med, rng, case["hindi"], number)
            size = 24 if hw else 22
            for k, part in enumerate(wrap(text, size, hw, PAGE_W - 140)):
                x = 60 if k == 0 else 110  # continuation lines are indented
                w = draw_text(page, (x, y), part, size, hw, rng)
                if med is case["crossed"]:
                    # Struck through twice, like a doctor cancelling a line.
                    d.line((x - 5, y + 18, x + w, y + 14), fill=(25, 40, 120, 255), width=3)
                    d.line((x - 5, y + 24, x + w, y + 22), fill=(25, 40, 120, 255), width=2)
                y += 44 if hw else 38
            if med is not case["crossed"]:
                number += 1
            y += 18 if hw else 12

    draw_text(page, (PAGE_W - 330, PAGE_H - 150), "Signature: ________", 20, hw, rng)
    draw_text(page, (50, PAGE_H - 40), "Synthetic sample for testing – not a real prescription",
              13, False, rng)
    return page


def render_bill(case: dict, rng: random.Random) -> Image.Image:
    page = Image.new("RGBA", (PAGE_W, PAGE_H), (255, 255, 255, 255))
    d = ImageDraw.Draw(page)
    draw_text(page, (50, 40), rng.choice(["Jan Seva Medical Store", "New Life Pharmacy"]),
              34, False, rng, bold=True)
    draw_text(page, (50, 90), "GSTIN: SYNTHETIC · Bill No. " + str(rng.randint(1000, 9999)),
              18, False, rng)
    draw_text(page, (50, 120), f"Patient: {case['patients'][0]}", 20, False, rng)
    d.line((40, 160, PAGE_W - 40, 160), fill=(0, 0, 0, 255), width=2)
    cols = [50, 90, 470, 590, 690]
    for x, head in zip(cols, ["#", "Item", "Batch", "Qty", "Amount"], strict=True):
        draw_text(page, (x, 170), head, 20, False, rng, bold=True)
    y = 215
    for n, med in enumerate(case["groups"][0], 1):
        prefix = {"tablet": "TAB", "capsule": "CAP"}.get(med.form, "")
        item = f"{prefix} {med.name.upper()} {med.strength.replace(' ', '').upper()}".strip()
        row = [str(n), item, f"B{rng.randint(100, 999)}", f"{rng.randint(1, 3)}x10",
               f"{rng.randint(40, 400)}.00"]
        for x, cell in zip(cols, row, strict=True):
            draw_text(page, (x, y), cell, 17, False, rng)
        y += 40
    d.line((40, y + 10, PAGE_W - 40, y + 10), fill=(0, 0, 0, 255), width=1)
    draw_text(page, (50, PAGE_H - 40), "Synthetic sample for testing – not a real bill",
              13, False, rng)
    return page


def make_messy(page: Image.Image, capture: str, rng: random.Random) -> Image.Image:
    img = page.convert("RGB")
    if capture == "phone_photo":
        # Put the page on a table, tilt it, warp the perspective, add a shadow.
        bg = Image.new("RGB", (PAGE_W + 160, PAGE_H + 160),
                       rng.choice([(110, 80, 55), (70, 70, 75), (150, 140, 120)]))
        bg.paste(img, (80, 80))
        img = bg.rotate(rng.uniform(-7, 7), resample=Image.Resampling.BICUBIC,
                        fillcolor=bg.getpixel((5, 5)))
        j = lambda: rng.randint(0, 60)  # noqa: E731
        w, h = img.size
        img = img.transform((PAGE_W, PAGE_H), Image.Transform.QUAD,
                            (j(), j(), j(), h - j(), w - j(), h - j(), w - j(), j()),
                            Image.Resampling.BICUBIC)
        # A soft light-to-dark gradient, top-to-bottom or left-to-right.
        shadow = Image.linear_gradient("L")
        if rng.random() < 0.5:
            shadow = shadow.transpose(Image.Transpose.ROTATE_90)
        shadow = shadow.resize((PAGE_W, PAGE_H), Image.Resampling.BILINEAR)
        darkness = rng.uniform(0.25, 0.5)
        img = Image.composite(img, Image.eval(img, lambda v: int(v * (1 - darkness))),
                              Image.eval(shadow, lambda v: 255 - v // 2))
        img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.3)))
    elif capture == "low_quality":
        small = img.resize((int(PAGE_W * 0.45), int(PAGE_H * 0.45)), Image.Resampling.BILINEAR)
        img = small.resize((PAGE_W, PAGE_H), Image.Resampling.BILINEAR)
        img = img.filter(ImageFilter.GaussianBlur(0.6))
    else:  # scan: slight tilt only
        img = img.rotate(rng.uniform(-1.5, 1.5), resample=Image.Resampling.BICUBIC,
                         fillcolor=(252, 252, 247))
    return img


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def generate(out_dir: Path = OUT_DIR, n: int = N_CASES, seed: int = SEED) -> list[dict]:
    """Write images/ and cases.jsonl into out_dir; return the case records."""
    plan_rng = random.Random(seed)
    specials = SPECIALS[:]
    plan_rng.shuffle(specials)
    (out_dir / "images").mkdir(parents=True, exist_ok=True)

    records = []
    for i in range(n):
        rng = random.Random(seed * 1000 + i)
        case = build_case(i, specials[i], rng)
        page = render_bill(case, rng) if case["special"] == "pharmacy_bill" else (
            render_prescription(case, rng))
        image = make_messy(page, case["capture"], rng)
        name = f"rx-{i + 1:03d}.jpg"
        image.save(out_dir / "images" / name, "JPEG",
                   quality=rng.randint(40, 70) if case["capture"] != "scan" else 85)

        tags = ["source:synthetic", case["style"], case["capture"], case["special"]]
        if case["hindi"] and "hindi" not in tags:
            tags.append("hindi")
        records.append({
            "id": f"rx-{i + 1:03d}",
            "image": f"images/{name}",
            "tags": tags,
            "gold": {
                "medicines": [m.gold() for group in case["groups"] for m in group],
                "multiple_patients": len(case["patients"]) > 1,
            },
        })

    with (out_dir / "cases.jsonl").open("w", encoding="utf8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records


if __name__ == "__main__":
    recs = generate()
    print(f"wrote {len(recs)} cases to {OUT_DIR}")
