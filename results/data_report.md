# Data report: SROIE (milestone 2)

All numbers below come from `notebooks/01_sroie_exploration.ipynb` (executed, outputs saved) or from small checks run on its output files.

## Source and licence
- Source: https://huggingface.co/datasets/mp-02/sroie (third-party copy of ICDAR 2019 SROIE, downloaded with `snapshot_download`, repo_type="dataset").
- Revision (commit): `f845db1c2ccaf883550320fe450d1e723374be32` (last modified 2024-08-26).
- Licence: **not verified**. Research use only, do not redistribute. `data/` stays out of Git. The mirror has no licence tag. (Copied from `results/data_choice.md`.)
- Files: `data/raw/sroie_hf/` (2 parquet files, about 99 MB on disk).

## What the data looks like
- Each receipt: image, list of words, one box per word, one tag per word (0 COMPANY, 1 DATE, 2 ADDRESS, 3 TOTAL, 4 O).
- No file names and no ready-made vendor/date/total strings. The images are PNG, **all resized to height 512 px** (width 133 to 497, mean 264). They are small, so OCR on them may be weak. Tell the ocr-agent.
- Images were saved as `data/processed/sroie_images/<image_id>.png` (973 files). `image_id` = `train_NNNN` / `test_NNNN` = row number in the original split.

## How the labels were built
For each field: take all words with the tag, keep reading order, join with one space.
- No tagged word: field left empty (NaN). Nothing invented.
- Several separate spans (gaps between tagged words): all are joined in order. The count is kept in `n_vendor_spans`, `n_date_spans`, `n_total_spans`.
- Text is kept raw (no clean-up). Totals can contain `RM` (107 receipts: train 59, val 4, test 44, for example `RM 64.70` or `RM3.00`). Dates can have stray characters (for example `:05/02/2018`, `AT:21/01/2018`, `[19/06/17]`). Milestone 3 must normalise both sides before scoring F1.

## Files for the next milestones
- `data/labels/sroie_labels.csv`: image_id, split, vendor, date, total, image_path, dup_of_test, n_vendor_spans, n_date_spans, n_total_spans, width, height, sha256 (973 rows).
- `data/labels/split.csv`: image_id, split (train/val/test).
- Word boxes and tags for LayoutLMv3 are still in the parquet files (`data/raw/sroie_hf/data/`). They are not copied into the CSV.

## Counts
| Split | Receipts | Missing vendor | Missing date | Missing total |
|---|---|---|---|---|
| train | 532 | 9 | 4 | 2 |
| val | 94 | 2 | 2 | 0 |
| test | 347 | 14 | 10 | 1 |
| all | 973 | 25 | 16 | 3 |

Spans: vendor has 2 spans in 20 receipts (train 13, val 2, test 5); date in 4; total never. Totals: median 26.75, max 7838.80 (RM). 24 different date patterns, most common `99/99/9999` (509), `99-99-99` (113), `99-99-9999` (108), `99 AAA 9999` (80). Vendor name length: median 24 characters (7 to 59).

## Split recipe
1. TEST = the dataset's own test set (347). Locked: no training, no tuning.
2. VAL = about 15 percent of the original train (626): groups of identical images (same SHA-256) are shuffled with `numpy.random.RandomState(42)` and added to val until at least 94 receipts (round(0.15 x 626)). Rest = train (532).
3. Checks run: no id appears in two sets (asserted); train/val share 0 images by fingerprint.
(The mirror has 347 test images, not the 400 of the official test set. Reason not verified.)

## Leakage checks
- Exact duplicate images: 15 groups (30 receipts). Inside test only: 3 groups. Inside train only: 5 groups (kept together by the grouped split). **Train and test: 6 groups. Val and test: 1 group.**
- So 7 receipts in train/val are exact copies of a test image (train_0073, train_0080 (val), train_0224, train_0234, train_0238, train_0240, train_0453). They are flagged `dup_of_test = True` in `sroie_labels.csv`. I did not change the test set or the split. **Decision for the boss: drop these 7 from training/validation (recommended, nothing is lost in test).**
- Same full label text (vendor + date + total) in test and train: 8 of the 324 test receipts that have all three fields (for example test_0341 `RESTORAN WAN SHENG 01-06-2018 4.80`). Some may be the same receipt photographed again, some may be real repeats. Not removed, only listed in the notebook.

## Label problems found
Tagged words are not always right. Spot check of 10 random receipts (seed 7, compared by eye with the images, no OCR):
- 7 of 10 fully correct (train_0392, train_0221, train_0500, train_0014, train_0225, train_0008, test_0168).
- test_0024: vendor and date are **missing** although the image has a restaurant name and a date. Total correct.
- test_0171: total is `105.00` but the receipt shows TOTAL 108.00 (105.00 is the sub-total). **Probably wrong.**
- train_0624: vendor `GL HANDICRAFT & TAIL ORING` has a split word (image: TAILORING). Small.
Other problems seen in the code output:
- train_0000: vendor is only `TAMAN DAYA,`; the shop name at the top of the receipt (`TAN WOON YANN BOOK TA .K(TAMAN DAYA) SDN BND`) is not tagged, and the same words are also tagged as part of the address. So the tags look made by matching strings to words, and they can be partial.
- Vendor with 2 spans often shows a repeated name (for example `DOMINO'S PIZZA DOMINO'S PIZZA`), which is a duplicated name in the label text.
- Missing fields: 25 vendors, 16 dates, 3 totals.
Estimated rate from 10 receipts is only a rough guide (2 to 3 problems in 10); it is not a measured error rate.

## Things the boss must know
1. Licence not verified; do not commit or share the images.
2. Labels are "tagged words" from a third-party copy, not the official key files. They have errors. F1 on the baseline will be a bit off because of label noise. Option: cross-check against the official key files later (needs GitHub copy, not approved yet).
3. Decide on the 7 duplicate-of-test receipts (flag `dup_of_test`).
4. Normalise `RM`, `:` and brackets in totals/dates before scoring.
5. Images are only 512 px high, which may hurt OCR.
6. The test set has 14 missing vendors and 10 missing dates. Decide whether to score only receipts that have the field (recommended, report the count).

## Re-run
```
F:/oussama/fatoura-ai/.venv/Scripts/python.exe -m pip install -r F:/oussama/fatoura-ai/requirements.txt   # or only the "Milestone 2" lines
cd F:/oussama/fatoura-ai && .venv/Scripts/python.exe -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='mp-02/sroie', repo_type='dataset', local_dir='data/raw/sroie_hf', revision='f845db1c2ccaf883550320fe450d1e723374be32')"
cd F:/oussama/fatoura-ai/notebooks && ../.venv/Scripts/python.exe -m nbconvert --to notebook --execute --inplace 01_sroie_exploration.ipynb
```

## Update: duplicates excluded (approved by Oussama)
7 train/val receipts were exact copies of test images (train_0073, train_0080, train_0224, train_0234, train_0238, train_0240, train_0453). Their `split` is now `excluded` in `data/labels/split.csv` and `sroie_labels.csv`. Files were not deleted. Final counts: train 526, val 93, test 347, excluded 7. Code that trains or tunes must read only `train` and `val`.
