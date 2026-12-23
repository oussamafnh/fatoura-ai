"""Rule baseline scores with the fast OCR settings. Prints and saves numbers only.

Run from the project root:  .venv/Scripts/python.exe results/run_baseline_fast.py
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, ".")
from src.evaluate import score
from src.extract import extract_fields


def run(gold, cache):
    """Score every gold receipt that has a cached OCR file."""
    gold = gold[[os.path.exists(f"{cache}/{i}.json") for i in gold.image_id]]
    preds = []
    for i in gold.image_id:
        with open(f"{cache}/{i}.json", encoding="utf-8") as fh:
            preds.append({"image_id": i, **extract_fields(json.load(fh))})
    return len(gold), score(pd.DataFrame(preds), gold)


mor = pd.read_csv("data/labels/moroccan_labels.csv", dtype=str, encoding="utf-8-sig")
split = pd.read_csv("data/labels/moroccan_map.csv")[["image_id", "split"]]
mor = mor.drop(columns="split").merge(split, on="image_id")
sroie = pd.read_csv("data/labels/sroie_labels.csv", dtype=str)
fast = "data/processed/ocr_cache_fast"

sets = [("Moroccan dev", mor[mor.split == "dev"], fast + "/final_dev"),
        ("Moroccan test", mor[mor.split == "test"], fast + "/final_test"),
        ("SROIE val", sroie[sroie.split == "val"], fast + "/sroie"),
        ("SROIE test", sroie[sroie.split == "test"], fast + "/sroie")]

out = ["# Rule baseline with the fast OCR", "",
       "Made by `results/run_baseline_fast.py`. Same rules as `baseline.md`, but the text comes from the fast",
       "OCR settings in `src/ocr.py` (small models, detector side 1280). Vendor = exact match after cleaning.", "",
       "| Set | Receipts | Field | Correct / labelled | F1 |", "|---|---|---|---|---|"]
for name, gold, cache in sets:
    n, s = run(gold, cache)
    for f in ["vendor", "date", "total"]:
        out.append(f"| {name} | {n} | {f} | {s[f]['n_correct']} / {s[f]['n_gold']} | {s[f]['f1']:.2f} |")
    out.append(f"| {name} | {n} | macro | | {s['macro_f1']:.2f} |")
out += ["", "## Read these numbers with care",
        "- The old OCR (`baseline.md`) scored Moroccan dev vendor 17 / 21; the fast OCR scores 13 / 21 here (an earlier",
        "  run with the same settings gave 14 / 21, so the OCR output is not perfectly repeatable). Date and total are unchanged.",
        "- Moroccan test: 10 receipts, one receipt moves a score by 10 points.",
        "- SROIE test (347) is scored here for the first time. SROIE val (93) now includes all its receipts; the old",
        "  partial row in `baseline.md` used 60. Keep SROIE test untouched when changing the rules.",
        "- Vendor on SROIE is low (0.36 to 0.42): the rules look for a shop name at the top, but many SROIE receipts differ.",
        ]
open("results/baseline_fast.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
