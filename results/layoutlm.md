# LayoutLMv3 against the rule baseline

Made by `results/run_layoutlm.py`. Rules = the numbers already in `baseline_fast.md` (not recomputed).
Both use the same fast OCR text and the same `score()` in `src/evaluate.py`.

| Set | Receipts | Field | Rules correct / labelled | Rules F1 | LayoutLMv3 correct / labelled | LayoutLMv3 F1 |
|---|---|---|---|---|---|---|
| SROIE val | 93 | vendor | 32 / 91 | 0.36 | 47 / 91 | 0.57 |
| SROIE val | 93 | date | 70 / 91 | 0.84 | 71 / 91 | 0.84 |
| SROIE val | 93 | total | 63 / 93 | 0.72 | 77 / 93 | 0.87 |
| SROIE val | 93 | macro | | 0.64 | | 0.76 |
| SROIE test | 347 | vendor | 140 / 333 | 0.42 | 191 / 333 | 0.64 |
| SROIE test | 347 | date | 252 / 337 | 0.84 | 250 / 337 | 0.82 |
| SROIE test | 347 | total | 234 / 346 | 0.73 | 260 / 346 | 0.82 |
| SROIE test | 347 | macro | | 0.66 | | 0.76 |
| Moroccan dev | 21 | vendor | 13 / 21 | 0.62 | 0 / 21 | 0.00 |
| Moroccan dev | 21 | date | 21 / 21 | 1.00 | 8 / 21 | 0.50 |
| Moroccan dev | 21 | total | 21 / 21 | 1.00 | 3 / 21 | 0.22 |
| Moroccan dev | 21 | macro | | 0.87 | | 0.24 |
| Moroccan test | 10 | vendor | 10 / 10 | 1.00 | 2 / 10 | 0.31 |
| Moroccan test | 10 | date | 9 / 10 | 0.90 | 0 / 10 | 0.00 |
| Moroccan test | 10 | total | 9 / 10 | 0.90 | 0 / 10 | 0.00 |
| Moroccan test | 10 | macro | | 0.93 | | 0.10 |

## Training

- Model: microsoft/layoutlmv3-base (licence CC BY-NC-SA 4.0). Seed 42. fp16, batch 2 x accumulation 4, max 512 tokens, stride 128.
- Train receipts: 526 (SROIE train only). Maximum epochs per run: 8.
- Chosen by val macro F1: learning rate 5e-05, epoch 8 (val macro F1 0.761).
- Training time: lr 2e-05: 6.8 min, lr 5e-05: 6.9 min. Whole script: 14.9 min.
- Receipts above 512 tokens (need more than one window): {'train': 1, 'val': 0, 'test': 1, 'moroccan': 5}.

## Val scores per epoch

| lr | epoch | train loss | vendor F1 | date F1 | total F1 | macro F1 |
|---|---|---|---|---|---|---|
| 2e-05 | 1 | 0.535 | 0.42 | 0.82 | 0.64 | 0.626 |
| 2e-05 | 2 | 0.068 | 0.54 | 0.83 | 0.80 | 0.721 |
| 2e-05 | 3 | 0.045 | 0.55 | 0.83 | 0.81 | 0.730 |
| 2e-05 | 4 | 0.037 | 0.56 | 0.83 | 0.84 | 0.742 |
| 2e-05 | 5 | 0.029 | 0.58 | 0.84 | 0.84 | 0.753 |
| 2e-05 | 6 | 0.023 | 0.56 | 0.83 | 0.84 | 0.742 |
| 2e-05 | 7 | 0.018 | 0.58 | 0.84 | 0.84 | 0.751 |
| 2e-05 | 8 | 0.016 | 0.55 | 0.84 | 0.84 | 0.743 |
| 5e-05 | 1 | 0.403 | 0.52 | 0.81 | 0.63 | 0.654 |
| 5e-05 | 2 | 0.066 | 0.53 | 0.82 | 0.82 | 0.724 |
| 5e-05 | 3 | 0.043 | 0.58 | 0.83 | 0.83 | 0.744 |
| 5e-05 | 4 | 0.033 | 0.54 | 0.84 | 0.85 | 0.741 |
| 5e-05 | 5 | 0.024 | 0.56 | 0.82 | 0.81 | 0.732 |
| 5e-05 | 6 | 0.021 | 0.56 | 0.84 | 0.86 | 0.751 |
| 5e-05 | 7 | 0.014 | 0.55 | 0.84 | 0.87 | 0.752 |
| 5e-05 | 8 | 0.010 | 0.57 | 0.84 | 0.87 | 0.761 |

## Words matched to the gold answer (receipts)

Found = the gold answer was located in the OCR words. Not found = the field stays O on that receipt. No gold = nothing to find.
Only train labels were used for training; val and test were only counted.

| Split | Receipts | Field | Found | Not found | No gold |
|---|---|---|---|---|---|
| train | 526 | vendor | 349 | 168 | 9 |
| train | 526 | date | 426 | 96 | 4 |
| train | 526 | total | 460 | 64 | 2 |
| val | 93 | vendor | 59 | 32 | 2 |
| val | 93 | date | 73 | 18 | 2 |
| val | 93 | total | 83 | 10 | 0 |
| test | 347 | vendor | 222 | 111 | 14 |
| test | 347 | date | 258 | 79 | 10 |
| test | 347 | total | 294 | 52 | 1 |

## Read these numbers with care
- Moroccan test has 10 receipts: one receipt moves a score by 10 points. Moroccan dev has 21.
- The model was trained on SROIE only. The Moroccan receipts are a different kind of document, so those rows test transfer.
- The SROIE test split and the Moroccan test split were scored once, after the settings were chosen on val.
- Settings were chosen among only the learning rates and epochs shown above; val has 93 receipts, so small gaps are noise.
- Fields that were not found in the OCR words are left as O in training, so the model also sees some true answers labelled as O.
- A field the OCR misread cannot be fixed by the model: it only picks words, it does not rewrite them.
- Vendor is exact match after cleaning, as in the rules table.
