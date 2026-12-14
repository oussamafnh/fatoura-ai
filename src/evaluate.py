"""Scorer for the receipt extractor: F1 per field (vendor, date, total).

Owned by ml-agent. Pure Python + pandas, no Streamlit, no heavy imports.

HOW WE SCORE (read this before an interview)
--------------------------------------------
We compare a prediction table with a gold table (the true labels). Both have
one row per receipt (image_id) and the columns vendor, date, total.
Each field is scored on its own.

1. Only receipts where the gold value exists are scored. If the gold label is
   empty (or cannot be read after cleaning), we have nothing to compare to, so
   the receipt is skipped for that field.
2. Before comparing, both values are cleaned ("normalized"):
   - total : "RM 1,234.50" and "1.234,50" both become the number 1234.5
   - date  : "05/02/2018", ":05/02/2018", "5 FEB 2018" all become "2018-02-05"
             (day first, because Morocco and Malaysia write day/month/year)
   - vendor: upper case, punctuation removed, spaces collapsed, "S.A.R.L" = "SARL"
3. Counts per field:
   - n_gold    = receipts with a gold value (what we should find)
   - n_pred    = of those, receipts where the model gave a non-empty answer
   - n_correct = of those, answers equal to gold after cleaning
4. Metrics:
   - precision = n_correct / n_pred   (when the model answers, how often is it right?)
   - recall    = n_correct / n_gold   (of everything to find, how much did it find right?)
   - f1        = 2 * P * R / (P + R)  (one number; 0 if P and R are both 0)
   Why these definitions: a MISSING answer only lowers recall (the model
   did not claim anything, so it cannot be "wrong"). A WRONG answer lowers
   both precision and recall (it claimed something false AND did not find
   the right value). So guessing is not free, and staying silent is not free.
5. macro_f1 = plain average of the three F1 values (vendor, date, total).
6. vendor_fuzzy (extra, NOT the main metric): share of vendors whose cleaned
   text is at least 90% similar to gold (difflib ratio >= 0.9). It forgives
   small OCR slips such as one wrong letter.
"""

import difflib
import re
from datetime import date as _date

import pandas as pd

FIELDS = ("vendor", "date", "total")

# Words/symbols we strip before reading a total.
_CURRENCY_WORDS = ["MAD", "DHS", "DH", "EUR", "RM", "USD", "TTC"]

_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "SEPT": 9, "OCT": 10, "NOV": 11, "DEC": 12,
    # French (the lookup tries the first 4 letters, then the first 3)
    "JANV": 1, "FEV": 2, "FEVR": 2, "MARS": 3, "AVR": 4, "MAI": 5,
    "JUIN": 6, "JUIL": 7, "AOU": 8, "AOUT": 8,
}


def _to_text(value):
    """Turn any cell (str, float, NaN, None) into a plain string ('' if empty)."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


# ----------------------------------------------------------------- normalizers

def normalize_total(text):
    """Return the total as a float rounded to 2 decimals, or None.

    Handles "1,234.50", "1.234,50", "123,50", "RM 12.00", "12 DH".
    Rule for the decimal separator:
      - both "." and "," present: the LAST one is the decimal point.
      - only one kind, repeated ("1,234,567"): it is a thousands separator.
      - only one kind, once: if exactly 3 digits follow it ("1,234") it is a
        thousands separator, otherwise ("123,50") it is the decimal point.
    """
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        if pd.isna(text):
            return None
        return round(float(text), 2)
    s = _to_text(text).upper()
    if not s:
        return None
    for word in _CURRENCY_WORDS:
        s = s.replace(word, " ")
    s = s.replace("$", " ").replace("€", " ")
    s = re.sub(r"\s+", "", s)  # "1 234,50" -> "1234,50"
    m = re.search(r"\d[\d.,]*", s)
    if not m:
        return None
    num = m.group(0).rstrip(".,")
    if "." in num and "," in num:
        decimal = "." if num.rfind(".") > num.rfind(",") else ","
        thousands = "," if decimal == "." else "."
        num = num.replace(thousands, "").replace(decimal, ".")
    else:
        sep = "." if "." in num else ("," if "," in num else None)
        if sep:
            parts = num.split(sep)
            if len(parts) > 2 or (len(parts[-1]) == 3 and 1 <= len(parts[0]) <= 3 and parts[0] != "0"):
                num = "".join(parts)  # thousands separator
            else:
                num = parts[0] + "." + parts[1]  # decimal separator
    try:
        return round(float(num), 2)
    except ValueError:
        return None


def _make_iso(day, month, year):
    """Build 'YYYY-MM-DD' from ints, or None if it is not a real calendar date."""
    if year < 100:  # two-digit year: 00-69 -> 2000s, 70-99 -> 1900s
        year += 2000 if year < 70 else 1900
    try:
        return _date(year, month, day).isoformat()
    except ValueError:
        return None


def normalize_date(text):
    """Return an ISO date 'YYYY-MM-DD', or None.

    Day-first is the default (05/02/2018 = 5 February). Exception: if the second
    number is above 12 and the first is 12 or less, it can only be month-first
    (12/28/2017 = 28 December 2017). Also reads "OCT 3, 2016".
    """
    s = _to_text(text)
    if not s:
        return None
    # 1) year first: 2018-02-05, 2018/02/05, 2018.02.05
    m = re.search(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)", s)
    if m:
        return _make_iso(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    # 2) day first, numeric: 05/02/2018, 05-02-18, 05.02.2018
    m = re.search(r"(?<!\d)(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4}|\d{2})(?!\d)", s)
    if m:
        first, second = int(m.group(1)), int(m.group(2))
        if second > 12 and first <= 12:  # cannot be a month -> month-first
            first, second = second, first
        return _make_iso(first, second, int(m.group(3)))
    # 3) day + month name: 5 FEB 2018, 05-Feb-18, 5 February 2018
    m = re.search(r"(?<!\d)(\d{1,2})[\s\-/.,]*([A-Za-z]{3,9})[\s\-/.,]*(\d{4}|\d{2})(?!\d)", s)
    if m:
        month = _MONTHS.get(m.group(2).upper()[:4]) or _MONTHS.get(m.group(2).upper()[:3])
        if month:
            return _make_iso(int(m.group(1)), month, int(m.group(3)))
    # 4) month name first: OCT 3, 2016
    m = re.search(r"(?<![A-Za-z])([A-Za-z]{3,9})\.?\s*(\d{1,2})\s*,\s*(\d{4})(?!\d)", s)
    if m:
        month = _MONTHS.get(m.group(1).upper()[:4]) or _MONTHS.get(m.group(1).upper()[:3])
        if month:
            return _make_iso(int(m.group(2)), month, int(m.group(3)))
    return None


# Single letters separated by dots: "S.A.R.L", "S.A", also with a stray space "S.A .R.L".
_DOTTED_ABBREVIATION = re.compile(r"(?<![^\W\d_])(?:[^\W\d_]\s*\.\s*)+[^\W\d_](?![^\W\d_])")


def normalize_vendor(text):
    """Upper case, punctuation removed, spaces collapsed. None if nothing is left.

    Dotted abbreviations become one word first: "S.A.R.L" -> "SARL", "S.A" -> "SA".
    """
    s = _to_text(text).upper()
    s = _DOTTED_ABBREVIATION.sub(lambda m: re.sub(r"[.\s]", "", m.group(0)) + " ", s)
    s = re.sub(r"[^\w]+", " ", s).replace("_", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def _alnum(text):
    """Fallback key for dates we cannot parse: letters and digits only, upper case."""
    s = re.sub(r"[^0-9A-Za-z]", "", _to_text(text)).upper()
    return s or None


def _key(field, value):
    """The cleaned value used to compare and to decide 'is it present?'.

    For dates that cannot be parsed we fall back to the alphanumeric string,
    so a weird gold date can still be matched exactly.
    """
    if field == "total":
        return normalize_total(value)
    if field == "date":
        return normalize_date(value) or _alnum(value)
    if field == "vendor":
        return normalize_vendor(value)
    raise ValueError(f"unknown field: {field}")


def field_correct(field, pred, gold):
    """True if the prediction equals gold after cleaning. False if either is empty."""
    g = _key(field, gold)
    p = _key(field, pred)
    if g is None or p is None:
        return False
    if field == "date":
        # If gold parsed to an ISO date, pred must parse to the same ISO date.
        # If gold did not parse, both sides are in the alphanumeric fallback.
        return p == g
    return p == g


# --------------------------------------------------------------------- scoring

def _align(pred_df, gold_df):
    """Return one table: image_id, then gold_<field> and pred_<field> columns.

    Every gold receipt is kept. A receipt missing from pred_df counts as 'no prediction'.
    """
    def prep(df, prefix):
        df = df.reset_index() if "image_id" not in df.columns else df.copy()
        df = df.drop_duplicates("image_id")
        cols = {f: f"{prefix}_{f}" for f in FIELDS}
        for f in FIELDS:
            if f not in df.columns:
                df[f] = None
        return df[["image_id", *FIELDS]].rename(columns=cols)

    return prep(gold_df, "gold").merge(prep(pred_df, "pred"), on="image_id", how="left")


def _prf(n_gold, n_pred, n_correct):
    precision = n_correct / n_pred if n_pred else 0.0
    recall = n_correct / n_gold if n_gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return precision, recall, f1


def score(pred_df, gold_df):
    """Score predictions against gold. See the module docstring for definitions.

    Returns {field: {n_gold, n_pred, n_correct, precision, recall, f1}, ...,
             "vendor_fuzzy": float, "macro_f1": float}
    """
    both = _align(pred_df, gold_df)
    result = {}
    for f in FIELDS:
        n_gold = n_pred = n_correct = 0
        for g_raw, p_raw in zip(both[f"gold_{f}"], both[f"pred_{f}"]):
            if _key(f, g_raw) is None:
                continue  # no gold -> skip this receipt for this field
            n_gold += 1
            if _key(f, p_raw) is None:
                continue  # no prediction -> only hurts recall
            n_pred += 1
            if field_correct(f, p_raw, g_raw):
                n_correct += 1
        p, r, f1 = _prf(n_gold, n_pred, n_correct)
        result[f] = {"n_gold": n_gold, "n_pred": n_pred, "n_correct": n_correct,
                     "precision": p, "recall": r, "f1": f1}

    # Extra: forgiving vendor match (similarity >= 0.9).
    close = total = 0
    for g_raw, p_raw in zip(both["gold_vendor"], both["pred_vendor"]):
        g, p = normalize_vendor(g_raw), normalize_vendor(p_raw)
        if g is None:
            continue
        total += 1
        if p is not None and difflib.SequenceMatcher(None, p, g).ratio() >= 0.9:
            close += 1
    result["vendor_fuzzy"] = close / total if total else 0.0
    result["macro_f1"] = sum(result[f]["f1"] for f in FIELDS) / len(FIELDS)
    return result


def errors(pred_df, gold_df, field):
    """Receipts where gold exists but the prediction is wrong or missing.

    Columns: image_id, gold, pred (raw text, for reading by a human).
    """
    both = _align(pred_df, gold_df)
    rows = []
    for _, r in both.iterrows():
        g_raw, p_raw = r[f"gold_{field}"], r[f"pred_{field}"]
        if _key(field, g_raw) is None:
            continue
        if not field_correct(field, p_raw, g_raw):
            rows.append({"image_id": r["image_id"], "gold": _to_text(g_raw), "pred": _to_text(p_raw)})
    return pd.DataFrame(rows, columns=["image_id", "gold", "pred"])


if __name__ == "__main__":
    print("evaluate.py is a library. Use:\n"
          "  from src.evaluate import score, errors\n"
          "  score(pred_df, gold_df)   # both need image_id, vendor, date, total")
