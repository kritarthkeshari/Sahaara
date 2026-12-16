# Data card: E1 prescription extraction

60 synthetic prescription images with gold labels, for scoring how well the AI turns a prescription photo into a medicine schedule.

## How it was made
Everything comes from [generate.py](generate.py), with a fixed seed, so anyone can rebuild the exact dataset:

```
docker compose run --rm --no-deps api python -m evals.datasets.rx.generate
```

1. **The label comes first.** For each case, the script picks a structured list of medicines: name, strength, form, dose, frequency, times of day, days, duration and instructions. That list is the gold label.
2. **Then it writes the medicines the way Indian prescriptions do:** OD, BD, TDS, HS, SOS and PRN, the 1-0-1 dose pattern, ½ tab, "x 1 mth", Hindi ("1 गोली रात को", "खाने के बाद") and Roman Hindi ("khane ke baad").
3. **Then it draws the page and makes it messy:** handwriting-style slanted blue ink, phone photos (tilt, perspective, table background, shadow, blur, JPEG noise), low-resolution scans, crossed-out lines, pharmacy bills, and two patients on one page.

No labels were written or changed by hand after looking at an image. A test (`test_committed_labels_match_the_generator`) checks that the committed `cases.jsonl` is exactly what the generator produces.

**Privacy:** every clinic, doctor and patient is fictional. Each image is marked "Synthetic sample for testing", and there are no phone numbers. Real prescriptions never enter this repo; they stay in a private folder outside it.

## What's in it
| Feature | Cases | What it tests |
|---|---|---|
| Handwriting-style / printed | 32 / 28 | Reading slanted, wobbly text |
| Phone photo / low quality / clean scan | 35 / 13 / 12 | Tilt, shadow, blur, low resolution |
| Hindi or Roman-Hindi instructions | 21 | Mixed-language timings and food instructions |
| As-needed medicine (SOS / PRN) | 8 | **Must not become a daily reminder** |
| Weekly medicine (e.g. Vitamin D3 every Sunday) | 6 | Weekly frequency and the right day |
| Topical (gel, eye drops) | 5 | No tablet count; "apply locally" |
| Half tablet (½) | 5 | Dose of 0.5 |
| Missing timing | 4 | Only the name and strength are written: **don't invent a schedule** |
| Crossed-out line | 4 | The struck-through medicine must be left out |
| Pharmacy bill | 5 | A bill has no dosing: **don't invent one** |
| Two patients on one page | 3 | Must be noticed (`multiple_patients`) |
| Plain | 14 | Control group |

In total there are 155 medicines. Timings use three slots, matching the 1-0-1 notation: morning, afternoon and night ("bedtime" and "HS" count as night).

## Labelling rules
- BD (twice daily) means morning + night. TDS means morning + afternoon + night.
- As-needed medicines have no timings. Weekly medicines have exactly one day.
- Anything not written on the page is `null`, or an empty list: missing timing, pharmacy-bill dosing, "continue" with no duration.
- Instructions are kept but **not scored**, because they're free text.

## Known limits (stated in every report)
- **It isn't real handwriting.** "Handwriting-style" is a slanted typeface in blue ink. Real doctors' handwriting is much harder, so scores here will **overstate** real-world accuracy. Real prescriptions from the pilot family are tested separately, privately, and only reported as counts.
- The drug list is small: 22 common generics, no brand names. Real prescriptions often use brand names.
- One layout per type. Real clinics vary far more.
