"""Turn OCR lines into words, boxes and word labels for LayoutLMv3.

Owned by ml-agent. Pure Python + pandas, no torch, no Streamlit.

HOW THE LABELS ARE MADE (read this before an interview)
-------------------------------------------------------
The model reads WORDS with a BOX each, and gives each word a tag:
  O (nothing), B-VENDOR / I-VENDOR, B-DATE / I-DATE, B-TOTAL / I-TOTAL
B = first word of the field, I = the following words of the same field.

1. Words and boxes. Each OCR line is split on spaces. Each word gets a slice of
   the line box, in proportion to its characters (a longer word gets a wider slice).
   Boxes are scaled to 0..1000 by the image width and height (what LayoutLMv3 expects).
2. Finding the gold answer inside the OCR words (gold = the true label):
   - vendor: case, accents, spaces and punctuation are ignored. We look for the first run of
     consecutive words (it may cross lines) whose letters and digits spell the gold vendor.
   - date: a window of 1 to 4 words on one line matches when it reads as the same calendar
     date, or has the same groups of digits. Every occurrence is tagged.
   - total: a word matches when it is an amount equal to the gold number. If it appears
     several times, we keep the ones on a line (or row) that says TOTAL and tag all of them.
     If none is on a TOTAL line we tag only the LAST one.
3. Never guess. If a field cannot be found, that field stays O on the receipt and the
   receipt is counted as "not found" for it.
Only the train split keeps its labels. For val and test we only count the matches.
"""

import re
import unicodedata

import pandas as pd

from src.evaluate import normalize_date, normalize_total

FIELDS = ("vendor", "date", "total")
LABELS = ["O", "B-VENDOR", "I-VENDOR", "B-DATE", "I-DATE", "B-TOTAL", "I-TOTAL"]
LABEL2ID = {name: i for i, name in enumerate(LABELS)}

_AMOUNT_WORD = re.compile(r"(?:RM|MYR|MAD|DHS?|\$)?\s*\d[\d.,]*", re.IGNORECASE)
_TOTAL_LINE = re.compile(r"\bTOTAL\b", re.IGNORECASE)
_SUB_TOTAL = re.compile(r"SUB\s*-?\s*TOTAL", re.IGNORECASE)


def clean_letters(text):
    """Upper case, accents removed, only letters and digits kept ("Café S.A." -> "CAFESA")."""
    s = unicodedata.normalize("NFKD", str(text))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def split_line_words(text, box, width, height):
    """Split one OCR line into words, each with its share of the line box.

    box = 4 points [x, y] in image pixels. Returns [(word, [x0, y0, x1, y1]), ...]
    with the box scaled to 0..1000. The share is by character position in the line.
    """
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    n_chars = max(len(text), 1)

    def scale(value, size):
        return int(min(1000, max(0, round(value / size * 1000))))

    out = []
    for m in re.finditer(r"\S+", text):
        x0 = left + (right - left) * m.start() / n_chars
        x1 = left + (right - left) * m.end() / n_chars
        out.append((m.group(0), [scale(x0, width), scale(top, height),
                                 scale(x1, width), scale(bottom, height)]))
    return out


def words_and_boxes(ocr_lines, width, height):
    """All words of a receipt in reading order (the order of the OCR lines).

    Returns (words, boxes, line_ids). line_ids[i] = index of the OCR line of word i.
    """
    words, boxes, line_ids = [], [], []
    for n, line in enumerate(ocr_lines):
        for word, box in split_line_words(line.get("text") or "", line["box"], width, height):
            words.append(word)
            boxes.append(box)
            line_ids.append(n)
    return words, boxes, line_ids


def _find_vendor(words, gold):
    """First run of consecutive words that spells the gold vendor. Returns (start, end) or None."""
    target = clean_letters(gold)
    if not target:
        return None
    keys = [clean_letters(w) for w in words]
    for start, key in enumerate(keys):
        if not key or not target.startswith(key):
            continue
        spelled, last = "", start
        for j in range(start, len(words)):
            spelled += keys[j]
            if keys[j]:
                last = j
            if len(spelled) >= len(target):
                break
        if spelled == target:
            return start, last
    return None


def _find_dates(words, line_ids, gold):
    """Shortest windows (1 to 4 words, one line) that read as the gold date. List of (start, end)."""
    gold_iso = normalize_date(gold)
    gold_digits = re.findall(r"\d+", str(gold))
    for size in range(1, 5):
        found, next_free = [], 0
        for start in range(len(words) - size + 1):
            end = start + size - 1
            if start < next_free or line_ids[start] != line_ids[end]:
                continue
            text = " ".join(words[start:end + 1])
            same_date = gold_iso is not None and normalize_date(text) == gold_iso
            if same_date or (gold_digits and re.findall(r"\d+", text) == gold_digits):
                found.append((start, end))
                next_free = end + 1
        if found:
            return found
    return []


def _find_totals(words, boxes, line_ids, gold):
    """Indexes of the words that are the gold total (see the module docstring for the rule)."""
    amount = normalize_total(gold)
    if amount is None:
        return []
    candidates = []
    for i, word in enumerate(words):
        w = word.strip("*()[]:;")
        if _AMOUNT_WORD.fullmatch(w) and normalize_total(w) == amount:
            candidates.append(i)
    with_decimals = [i for i in candidates if re.search(r"[.,]", words[i])]
    candidates = with_decimals or candidates
    if len(candidates) <= 1:
        return candidates

    line_text = {}
    for i, n in enumerate(line_ids):
        line_text.setdefault(n, []).append(words[i])
    total_lines = [n for n, ws in line_text.items()
                   if _TOTAL_LINE.search(" ".join(ws)) and not _SUB_TOTAL.search(" ".join(ws))]
    total_rows = []
    for n in total_lines:
        members = [i for i, m in enumerate(line_ids) if m == n]
        total_rows.append((min(boxes[i][1] for i in members), max(boxes[i][3] for i in members)))

    def on_total_row(i):
        if line_ids[i] in total_lines:
            return True
        middle = (boxes[i][1] + boxes[i][3]) / 2
        return any(top <= middle <= bottom for top, bottom in total_rows)

    on_total = [i for i in candidates if on_total_row(i)]
    return on_total or [candidates[-1]]


def label_words(words, boxes, line_ids, gold):
    """Tag the words with the gold answers. gold = dict vendor/date/total (strings or empty).

    Returns (labels, found). labels = one tag name per word.
    found[field] = True (tagged), False (gold exists but not found in the words),
    None (no gold value for this field).
    """
    labels = ["O"] * len(words)
    found = {}

    def tag(field, start, end):
        labels[start] = "B-" + field.upper()
        for k in range(start + 1, end + 1):
            labels[k] = "I-" + field.upper()

    for field in FIELDS:
        value = gold.get(field)
        if value is None or pd.isna(value) or not str(value).strip():
            found[field] = None
            continue
        if field == "vendor":
            spans = [s for s in [_find_vendor(words, value)] if s]
        elif field == "date":
            spans = _find_dates(words, line_ids, value)
        else:
            spans = [(i, i) for i in _find_totals(words, boxes, line_ids, value)]
        for start, end in spans:
            tag(field, start, end)
        found[field] = bool(spans)
    return labels, found


def build_receipt(image_id, ocr_lines, width, height, gold=None, image_path=None, keep_labels=True):
    """One receipt as a dict: image_id, image_path, words, boxes, labels, found.

    keep_labels=False still counts the matches (found) but leaves every label as O.
    """
    words, boxes, line_ids = words_and_boxes(ocr_lines, width, height)
    if gold is None:
        labels, found = ["O"] * len(words), {f: None for f in FIELDS}
    else:
        labels, found = label_words(words, boxes, line_ids, gold)
        if not keep_labels:
            labels = ["O"] * len(words)
    return {"image_id": image_id, "image_path": image_path, "words": words,
            "boxes": boxes, "labels": labels, "found": found}


def load_receipts(labels_df, cache_dir, keep_labels):
    """Build receipts for every row of labels_df that has an OCR json in cache_dir.

    labels_df needs image_id, image_path, width, height, vendor, date, total.
    Returns (receipts, n_without_ocr).
    """
    import json
    import os

    receipts, missing = [], 0
    for row in labels_df.to_dict("records"):
        path = f"{cache_dir}/{row['image_id']}.json"
        if not os.path.exists(path):
            missing += 1
            continue
        with open(path, encoding="utf-8") as fh:
            ocr_lines = json.load(fh)
        receipts.append(build_receipt(row["image_id"], ocr_lines, float(row["width"]), float(row["height"]),
                                      gold=row, image_path=row["image_path"], keep_labels=keep_labels))
    return receipts, missing


def match_counts(receipts):
    """{field: {"found": n, "not_found": n, "no_gold": n}} over a list of receipts."""
    out = {f: {"found": 0, "not_found": 0, "no_gold": 0} for f in FIELDS}
    for r in receipts:
        for f in FIELDS:
            state = r["found"][f]
            out[f]["no_gold" if state is None else "found" if state else "not_found"] += 1
    return out
