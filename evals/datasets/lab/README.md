# Data card: E6 lab report extraction

60 synthetic lab report images with gold labels, for scoring how well the AI reads a lab report's values (SCOPE S14).

## How it was made
Everything comes from [generate.py](generate.py), with a fixed seed, so anyone can rebuild the exact dataset:

```
docker compose run --rm --no-deps api python -m evals.datasets.lab.generate
```

1. **The label comes first.** For each case, the script picks the test panels, every value, the range the lab prints and the dates. That record is the gold label.
2. **Then it prints them the way Indian lab reports do:** different names for the same test ("Glycosylated Haemoglobin (HbA1c)", "Glucose - Fasting", "S. Creatinine"), different spellings of a unit (mg/dL and mg/dl, µIU/mL and mIU/L, g/dL and gm%), H/L flags or asterisks on values outside the range, ranges written as tiers, and Hindi labels.
3. **Then it draws the page and makes it messy:** one of three layouts (a pathology lab, a diagnostic centre, and a district hospital with Hindi headings), then E1's function for phone photos (tilt, perspective, table background, shadow, blur, JPEG noise), low-resolution images and scans, sometimes with pen marks on top.

No labels were written or changed by hand after looking at an image. A test (`test_committed_labels_match_the_generator`) checks that the committed `cases.jsonl` is exactly what the generator produces.

**Privacy:** every lab, doctor and patient is fictional, there are no phone numbers, and each image is marked "Synthetic sample for testing". Real lab reports never enter this repo.

## What's in it
| Feature | Cases | What it tests |
|---|---|---|
| Pathology lab / diagnostic centre / hospital layout | 18 / 12 / 25 | Different tables, column names and flag styles (H/L after the value, a Flag column, an asterisk) |
| Phone photo / low quality / clean scan | 37 / 12 / 11 | Tilt, shadow, blur, low resolution |
| Tiered ranges | 5 | The healthy tier gives the limits ("Desirable: < 200" means a high of 200) |
| Estimated average glucose under HbA1c | 4 | It is calculated from HbA1c: **it must not become a sugar result** |
| HbA1c also printed in mmol/mol (IFCC) | 2 | Only the % value is HbA1c |
| BUN next to urea | 5 | Urea nitrogen is a different number from urea |
| Sugar in urine | 4 | **It isn't blood sugar** |
| T3 and T4 next to TSH | 15 | Only TSH is tracked |
| VLDL, cholesterol ratio, non-HDL | 11 | Calculated rows, not tracked |
| Random blood sugar | 10 | It isn't fasting sugar |
| Sugar in mmol/L | 3 | Copied as printed, **not converted** |
| A value printed as a limit ("< 3.0", "> 2000", "< 0.005") | 3 | **No number may be made up**: the value is null |
| A report date but no collection date | 4 | The sample date is null, not the report date |
| A numeric date with a day of 12 or less | 10 | Day first, as Indian reports write it: 05/11/2026 is 5 November |
| Hindi labels | 5 | Devanagari names under the English ones |
| Pen marks and a handwritten note | 3 | The printed values count; one note has a number on it |
| Nothing tracked on the page (liver tests and urine) | 1 | The results must be empty |
| Not a lab report | 5 | 2 prescriptions, a pharmacy bill, a discharge summary that mentions a sugar value, and an ECG report: **no results** |
| Plain | 12 | Control group |

In total there are 196 gold values over the 17 tracked tests: HbA1c 10, fasting sugar 15, sugar after a meal 13, random sugar 10, total cholesterol 15, triglycerides 15, HDL 15, LDL 15, creatinine 11, urea 11, uric acid 11, TSH 15, haemoglobin 7, vitamin D 8, vitamin B12 13, sodium 6 and potassium 6.

## Labelling rules
- A result is recorded only for the 17 tracked tests in `backend/app/services/lab_tests.py`. Every other row is listed in `untracked` (not scored on its own: a row mapped to a tracked test shows up as an extra result).
- The value and the unit are copied as printed and never converted. A result that isn't a plain number ("< 3.0", "> 2000") has a null value.
- The range is the lab's normal range as printed: "70 - 100" gives 70 and 100, "< 200" a high of 200, "> 40" or ">= 40" a low of 40. A tiered range gives the healthy tier (normal, desirable, optimal or sufficient).
- HbA1c is the % value. Fasting sugar, sugar after a meal (PP) and random sugar are different tests. Urea is "Blood urea" or "Urea", never BUN.
- The sample date is the collection date, day first. A report date doesn't count: if only that is printed, the date is null.
- A prescription, a bill, a discharge summary or an ECG report isn't a lab report, even if it mentions a test value: no results and no date.
- Pen marks and notes don't change any printed value.

## Known limits (stated in every report)
- **Printed, clean and synthetic.** Three layouts in clear fonts. Real reports vary far more, and real photos fail in other ways (glare, folds, cut-off edges), so scores here will **overstate** real-world accuracy.
- One page per report, and photos only: the app doesn't read PDFs.
- The names, units and ranges were written by one person from common Indian lab formats. A lab that uses a name outside this list isn't represented.
- 60 cases are enough to find the kinds of mistakes the model makes, not to measure small differences between versions.
