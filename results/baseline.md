# Rule baseline (milestone 3)

Made by `results/run_baseline.py`. Vendor = exact match after cleaning.

| Set | Receipts | Field | Correct / labelled | F1 |
|---|---|---|---|---|
| Moroccan dev | 21 | vendor | 17 / 21 | 0.81 |
| Moroccan dev | 21 | date | 21 / 21 | 1.00 |
| Moroccan dev | 21 | total | 21 / 21 | 1.00 |
| Moroccan dev | 21 | macro | | 0.94 |
| Moroccan test | 10 | vendor | 10 / 10 | 1.00 |
| Moroccan test | 10 | date | 9 / 10 | 0.90 |
| Moroccan test | 10 | total | 9 / 10 | 0.90 |
| Moroccan test | 10 | macro | | 0.93 |
| SROIE val (partial) | 60 | vendor | 21 / 58 | 0.37 |
| SROIE val (partial) | 60 | date | 51 / 58 | 0.92 |
| SROIE val (partial) | 60 | total | 41 / 60 | 0.71 |
| SROIE val (partial) | 60 | macro | | 0.67 |

## Read these numbers with care
- Moroccan dev is optimistic: the rules were written after reading its errors.
- 2 of the 10 Moroccan test receipts have a vendor that also appears in dev.
- 10 test receipts: one receipt moves a score by 10 points.
- SROIE val covers only the receipts OCR'd before the run was stopped. SROIE test is not scored.
