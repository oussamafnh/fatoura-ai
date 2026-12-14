"""Rule baseline scores. Prints and saves numbers only (no receipt content).

Run from the project root:  .venv/Scripts/python.exe results/run_baseline.py
"""
import glob
import json
import os
import sys

import pandas as pd

sys.path.insert(0, ".")
from src.evaluate import normalize_vendor, score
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
split = pd.read_csv("data/labels/moroccan_map.csv")[["image_id", "split"]]  # the fixed split
mor = mor.drop(columns="split").merge(split, on="image_id")
sroie = pd.read_csv("data/labels/sroie_labels.csv", dtype=str)

sets = [("Moroccan dev", mor[mor.split == "dev"], "data/processed/ocr_cache/moroccan"),
        ("Moroccan test", mor[mor.split == "test"], "data/processed/ocr_cache/moroccan"),
        ("SROIE val (partial)", sroie[sroie.split == "val"], "data/processed/ocr_cache/sroie")]

out = ["# Rule baseline (milestone 3)", "",
       "Made by `results/run_baseline.py`. Vendor = exact match after cleaning.", "",
       "| Set | Receipts | Field | Correct / labelled | F1 |", "|---|---|---|---|---|"]
for name, gold, cache in sets:
    n, s = run(gold, cache)
    for f in ["vendor", "date", "total"]:
        out.append(f"| {name} | {n} | {f} | {s[f]['n_correct']} / {s[f]['n_gold']} | {s[f]['f1']:.2f} |")
    out.append(f"| {name} | {n} | macro | | {s['macro_f1']:.2f} |")

dev_vendors = {normalize_vendor(v) for v in mor[mor.split == "dev"].vendor.dropna()}
seen = sum(normalize_vendor(v) in dev_vendors for v in mor[mor.split == "test"].vendor.dropna())
out += ["", "## Read these numbers with care",
        "- Moroccan dev is optimistic: the rules were written after reading its errors.",
        f"- {seen} of the 10 Moroccan test receipts have a vendor that also appears in dev.",
        "- 10 test receipts: one receipt moves a score by 10 points.",
        "- SROIE val covers only the receipts OCR'd before the run was stopped. SROIE test is not scored."]
open("results/baseline.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
