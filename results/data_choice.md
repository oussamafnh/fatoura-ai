# Dataset choice for milestone 2: SROIE or CORD

Date of research: 2026-12-13. Nothing was downloaded. I only read dataset pages, file listings and READMEs.
"not verified" means I could not find it in a source I read.

## Short answer

Use **SROIE (ICDAR 2019)**. CORD does not label vendor or date, and those are two of our three fields.

## Sources actually read

- CORD README: https://raw.githubusercontent.com/clovaai/cord/master/README.md
- CORD v2 on Hugging Face (API listing, README, dataset_infos.json): https://huggingface.co/datasets/naver-clova-ix/cord-v2
- SROIE challenge pages (overview, tasks, downloads): https://rrc.cvc.uab.es/?ch=13&com=introduction , https://rrc.cvc.uab.es/?ch=13&com=tasks , https://rrc.cvc.uab.es/?ch=13&com=downloads
- SROIE GitHub repo (README, LICENSE, file listing via API): https://github.com/zzzDavid/ICDAR-2019-SROIE
- SROIE Hugging Face mirror with word boxes and tags (API listing, README): https://huggingface.co/datasets/mp-02/sroie
- Other mirrors looked at only for licence tags: https://huggingface.co/datasets/arvindrajan92/sroie_document_understanding , https://huggingface.co/datasets/darentang/sroie
- Hugging Face search for "sroie" (list of mirrors and their licence tags)

## CORD (v2)

| Item | Finding |
|---|---|
| Source | Original: https://github.com/clovaai/cord . Hugging Face: https://huggingface.co/datasets/naver-clova-ix/cord-v2 (also v1 at naver-clova-ix/cord-v1, not read) |
| Licence | CC BY 4.0 (stated in the GitHub README and in the Hugging Face card/dataset_infos). CC BY 4.0 allows commercial use and portfolio use if you give credit (attribution). I have not read the full legal text, only the badge and link in the README. |
| Images and split | 1,000 receipts: train 800, validation 100, test 100 (GitHub README table and dataset_infos.json). The README says the full set has over 11,000 receipts, but only 1,000 are published. |
| Download size | 2,307,284,272 bytes (about 2.3 GB). I added up the 6 parquet files in the listing and the sum matches dataset_infos.json. Images are large (about 2.3 GB for 1,000 images). |
| Label format | Hugging Face has two columns: `image` and `ground_truth` (a JSON string). README describes `valid_line` (word boxes `quad`, `text`, `category`, `group_id`), plus `gt_parse` (tree of fields). Word boxes exist, so LayoutLM-style training is possible. |
| Vendor labelled? | **No.** The README says `store_info`, `payment_info` and `etc` were removed from the published classes for Indonesian legal reasons. No vendor class exists in the 30-class table. |
| Date labelled? | **No.** There is no date class in the class table I read (menu, void menu, subtotal, total only). |
| Total labelled? | Yes: `total.total_price`. |
| Language / country | Indonesian receipts (README abstract). |
| Known label problems | README says v2 corrected incorrect labels found in v1. Anything else: not verified. Receipts are mostly shop and restaurant receipts with many menu lines. |

Consequence: we could score only the total. We would have to label vendor and date ourselves.

## SROIE (ICDAR 2019, Scanned Receipts OCR and Information Extraction)

| Item | Finding |
|---|---|
| Official source | Challenge site https://rrc.cvc.uab.es/?ch=13 . The downloads page says you must register on the RRC portal to get the files. I did not register. |
| Easy sources (no registration) | GitHub repo https://github.com/zzzDavid/ICDAR-2019-SROIE (train part only, corrected labels). Hugging Face mirror https://huggingface.co/datasets/mp-02/sroie (train and test with word boxes and tags). Both are third-party copies, not the organisers. |
| Licence | **Not verified for the data.** I found no licence text for the dataset on the RRC pages I read. The GitHub repo LICENSE is MIT, but that covers that team's code, not the receipt images. The `mp-02/sroie` mirror has no licence tag. One other mirror (`arvindrajan92/sroie_document_understanding`) says MIT, and another (`luckyeven/SROIE2019`) says "unknown", so mirror tags are not reliable and disagree. Commercial use: not verified. CV/portfolio use for a research-type benchmark is very common, but I cannot confirm the terms. Action: after you register on the RRC portal, read the terms shown there and record them in the README. Do not redistribute the images in Git. |
| Images and split | GitHub README: 1,000 receipts, "trainval" 600 and "test" 400. The challenge pages do not give the counts, so the GitHub README is the source. The GitHub repo `data/img` has 626 files (about 354.8 MB), which is the train part. The `mp-02/sroie` mirror has train 626 and test 347 (973 in total, not 1,000). Why 27 are missing: not verified. There is no official validation split, so we make our own from train. |
| Download size | `mp-02/sroie`: 103,413,695 bytes (about 103 MB, two parquet files). GitHub repo: images 354,806,855 bytes + boxes 1,563,898 + key files 114,935 (train only). Original RRC download size: not verified. |
| Label format | Original: per image a `box` CSV (4 corner points + text per line, ICDAR2015 style) and a `key` JSON with `company`, `address`, `date`, `total` (GitHub README). `mp-02/sroie` has `image`, `words`, `bboxes`, `ner_tags` (class names S-COMPANY, S-DATE, S-ADDRESS, S-TOTAL, O). This is already the shape LayoutLMv3 token classification needs. |
| Vendor labelled? | Yes, `company`. |
| Date labelled? | Yes, `date`. |
| Total labelled? | Yes, `total`. |
| Language / country | Text is English letters and numbers; the RRC page mentions some Chinese characters that are ignored in the OCR task. Country: not verified from the sources I read. |
| Known label problems | GitHub README says the original dataset "has a few mistakes", fixed by their `scripts/check_data.py`. I did not read that script, so I cannot say how many or what kind. The key JSON holds whole strings, while `mp-02` has word-level tags. I did not check how the tags were created from the strings. Check this after download. Scoring F1 per field should compare the extracted string with the `key` value (after simple clean-up of case and spaces). |

## Recommendation: SROIE

Reasons, in simple words:

1. It has all three fields we need (vendor, date, total). CORD has only the total, so we could not measure F1 for vendor and date.
2. The labels already match our two uses: key JSON for scoring, and word + box + tag format for LayoutLMv3 later.
3. It is small (about 103 MB for the mirror), so downloads and experiments are fast. CORD is about 2.3 GB.
4. It is the standard benchmark for this exact task, so results are easy to explain in an interview.

Risks to handle:

- **Licence is not verified.** This is the main open point. Register on the RRC portal, read the terms, and write them in the README. Until then, treat the images as "research use, do not redistribute", and keep `data/` out of Git (it already is).
- The mirror has 347 test images, not 400, and I do not know why. Compare it against the official test set if we can get it.
- The mirror is third-party. I recommend checking some of its labels against the original key JSON files.
- No validation split exists: cut one out of train with a fixed random seed and save the list of image ids. The test set stays locked.
- Domain gap: the data is mostly English-language printed receipts, which is not French or Arabic. Our own receipts will cover that later.

CORD could still be added later as a second dataset for the total only, under CC BY 4.0. That is optional.

## Commands I would run (NOT run)

Option A, simple (Hugging Face mirror, about 103 MB). Run inside the project virtual environment:

```bash
pip install huggingface_hub datasets
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='mp-02/sroie', repo_type='dataset', local_dir='data/raw/sroie_hf')"
```

Option B, original-style files (train only, about 357 MB), to cross-check labels:

```bash
git clone --depth 1 https://github.com/zzzDavid/ICDAR-2019-SROIE.git data/raw/sroie_github
```

Option C, the official source: register at https://rrc.cvc.uab.es/ , open Challenges, SROIE 2019, Downloads, and download the files by hand into `data/raw/sroie_official/`.

If CORD were ever needed (about 2.3 GB):

```bash
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='naver-clova-ix/cord-v2', repo_type='dataset', local_dir='data/raw/cord_v2')"
```

## Open items for the boss

1. Approve downloading Option A (about 103 MB), and say whether to also do Option B for cross-checking.
2. Decide who registers on the RRC portal to read the real licence (needs the user, I will not register for them).
