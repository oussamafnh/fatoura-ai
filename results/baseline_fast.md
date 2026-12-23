# Rule baseline with the fast OCR

Made by `results/run_baseline_fast.py`. Same rules as `baseline.md`, but the text comes from the fast
OCR settings in `src/ocr.py` (small models, detector side 1280). Vendor = exact match after cleaning.

| Set | Receipts | Field | Correct / labelled | F1 |
|---|---|---|---|---|
| Moroccan dev | 21 | vendor | 13 / 21 | 0.62 |
| Moroccan dev | 21 | date | 21 / 21 | 1.00 |
| Moroccan dev | 21 | total | 21 / 21 | 1.00 |
| Moroccan dev | 21 | macro | | 0.87 |
| Moroccan test | 10 | vendor | 10 / 10 | 1.00 |
| Moroccan test | 10 | date | 9 / 10 | 0.90 |
| Moroccan test | 10 | total | 9 / 10 | 0.90 |
| Moroccan test | 10 | macro | | 0.93 |
| SROIE val | 93 | vendor | 32 / 91 | 0.36 |
| SROIE val | 93 | date | 70 / 91 | 0.84 |
| SROIE val | 93 | total | 63 / 93 | 0.72 |
| SROIE val | 93 | macro | | 0.64 |
| SROIE test | 347 | vendor | 140 / 333 | 0.42 |
| SROIE test | 347 | date | 252 / 337 | 0.84 |
| SROIE test | 347 | total | 234 / 346 | 0.73 |
| SROIE test | 347 | macro | | 0.66 |

## Read these numbers with care
- The old OCR (`baseline.md`) scored Moroccan dev vendor 17 / 21; the fast OCR scores 13 / 21 here (an earlier
  run with the same settings gave 14 / 21, so the OCR output is not perfectly repeatable). Date and total are unchanged.
- Moroccan test: 10 receipts, one receipt moves a score by 10 points.
- SROIE test (347) is scored here for the first time. SROIE val (93) now includes all its receipts; the old
  partial row in `baseline.md` used 60. Keep SROIE test untouched when changing the rules.
- Vendor on SROIE is low (0.36 to 0.42): the rules look for a shop name at the top, but many SROIE receipts differ.
