"""Counts of what the detail readers find on the DEV receipts. Prints numbers only.

Run from the project root:  .venv/Scripts/python.exe results/details_dev.py
These are consistency checks that need no labels. Only the dev split is read.
"""
import json
import re
import sys
from collections import Counter

import pandas as pd

sys.path.insert(0, ".")
from src.evaluate import normalize_total
from src.extract_details import check_details, extract_details, items_sum

TOLERANCE = 0.05
CACHE = "data/processed/ocr_cache_fast/final_dev"

ids = pd.read_csv("data/labels/moroccan_map.csv", dtype=str)
ids = ids[ids.split == "dev"].image_id.tolist()

found = Counter()
sum_ok = items_sum_ok = items_sum_known = 0
warning_kinds = Counter()
with_warning = 0
n = 0
for image_id in ids:
    try:
        with open(f"{CACHE}/{image_id}.json", encoding="utf-8") as fh:
            lines = json.load(fh)
    except OSError:
        continue
    n += 1
    d = extract_details(lines)
    for key in ("ht", "tva", "tva_rate", "ttc", "ice", "invoice_no", "phone"):
        if d[key]:
            found[key] += 1
    if d["items"]:
        found["items"] += 1
    ht, tva, ttc = (normalize_total(d[k]) for k in ("ht", "tva", "ttc"))
    if None not in (ht, tva, ttc):
        found["ht_tva_ttc_all_three"] += 1
        if abs(ht + tva - ttc) <= TOLERANCE:
            sum_ok += 1
    s = items_sum(d["items"])
    if s is not None and (ht is not None or ttc is not None):
        items_sum_known += 1
        if any(v is not None and abs(s - v) <= TOLERANCE for v in (ht, ttc)):
            items_sum_ok += 1
    warnings = check_details(d)
    if warnings:
        with_warning += 1
    for w in warnings:
        warning_kinds[re.sub(r"\d+\.\d+", "X", w)] += 1

print(f"Dev receipts read: {n}")
for key in ("ht", "tva", "tva_rate", "ttc", "ice", "invoice_no", "phone", "items"):
    print(f"  {key:11s} found on {found[key]} / {n}")
print(f"HT + TVA = TTC: {sum_ok} / {found['ht_tva_ttc_all_three']} receipts with all three amounts")
print(f"Items sum equals HT or TTC: {items_sum_ok} / {items_sum_known} receipts with items and an HT or TTC")
print(f"Receipts with at least one warning: {with_warning} / {n}")
for kind, count in warning_kinds.most_common():
    print(f"  {count} x {kind}")
