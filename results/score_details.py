"""Score the detail readers against data/labels/moroccan_details.csv.

Run from the project root:
    .venv/Scripts/python.exe results/score_details.py            (dev split)
    .venv/Scripts/python.exe results/score_details.py test --final   (only for the last check)

Blank label cells are skipped (not labelled). Prints correct / labelled for each field.
"""
import argparse
import json
import re
import sys

import pandas as pd

sys.path.insert(0, ".")
from src.evaluate import normalize_total
from src.extract_details import extract_details

FIELDS = ["ht", "tva_rate", "tva", "ttc", "ice", "invoice_no", "phone"]


def key(field, value):
    """The comparable form of a value for one field, or None if it is empty."""
    if value is None or (isinstance(value, float) and pd.isna(value)) or str(value).strip() == "":
        return None
    text = str(value).strip()
    if field in ("ht", "tva", "ttc"):
        return normalize_total(text)
    if field == "tva_rate":
        m = re.search(r"\d+(?:[.,]\d+)?", text)
        return float(m.group(0).replace(",", ".")) if m else None
    if field == "ice":
        return re.sub(r"\D", "", text) or None
    if field == "phone":
        digits = re.sub(r"\D", "", text)
        return digits[-9:] or None
    return re.sub(r"[^a-z0-9]", "", text.lower()) or None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("split", nargs="?", default="dev")
    parser.add_argument("--final", action="store_true", help="needed to score the test split")
    parser.add_argument("--labels", default="data/labels/moroccan_details.csv")
    parser.add_argument("--cache", default=None, help="folder of OCR json files (default: by split)")
    args = parser.parse_args()
    if args.split == "test" and not args.final:
        sys.exit("Refusing to score the test split without --final.")
    if args.split not in ("dev", "test"):
        sys.exit("The split must be dev or test.")
    cache = args.cache or f"data/processed/ocr_cache_fast/final_{args.split}"
    labels = pd.read_csv(args.labels, dtype=str, encoding="utf-8-sig")
    labels = labels[labels["split"] == args.split]
    correct = {f: 0 for f in FIELDS}
    labelled = {f: 0 for f in FIELDS}
    for _, row in labels.iterrows():
        try:
            with open(f"{cache}/{row['image_id']}.json", encoding="utf-8") as fh:
                pred = extract_details(json.load(fh))
        except OSError:
            continue
        for f in FIELDS:
            gold = key(f, row.get(f))
            if gold is None:
                continue
            labelled[f] += 1
            if key(f, pred[f]) == gold:
                correct[f] += 1
    print(f"Split: {args.split}")
    for f in FIELDS:
        print(f"  {f:11s} {correct[f]} / {labelled[f]}")


if __name__ == "__main__":
    main()
