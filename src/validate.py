"""Check the fields the user typed, before saving them. No Streamlit code here.

It reuses the cleaning functions of the scorer (src/evaluate.py), so the app and
the evaluation read dates and amounts the same way.
"""
import re
from datetime import date

from src.evaluate import normalize_date, normalize_total

# Currency words a user may type next to the amount.
_CURRENCY = re.compile(r"MAD|DHS|DH|EUR|USD|TTC|€|\$", re.IGNORECASE)


def validate_receipt(vendor, receipt_date, total, today=None):
    """Check and clean the three fields.

    Inputs are the strings typed by the user (None is treated as empty).
    `today` is only there so tests can fix the current date.

    Returns (clean, errors):
      - if everything is fine: ({"vendor": str, "receipt_date": "YYYY-MM-DD",
                                 "total": float}, [])
      - otherwise:             (None, [error message, ...])
    """
    errors = []
    today = today or date.today()

    vendor = " ".join(str(vendor or "").split())  # remove extra spaces
    if not vendor:
        errors.append("Vendor is empty. Type the name of the shop or company.")

    date_text = str(receipt_date or "").strip()
    iso = normalize_date(date_text)
    if not date_text:
        errors.append("Date is empty. Use day/month/year, for example 15/03/2024.")
    elif iso is None:
        errors.append(f"Date '{date_text}' is not a valid date. "
                      "Use day/month/year, for example 15/03/2024.")
    elif date.fromisoformat(iso) > today:
        errors.append(f"Date {iso} is in the future.")

    total_text = str(total or "").strip()
    # normalize_total picks the first number it finds, so "-5" or "12abc" would
    # pass. For typed input we first require that only one number is left.
    bare = re.sub(r"\s+", "", _CURRENCY.sub("", total_text))
    amount = normalize_total(bare) if re.fullmatch(r"\d[\d.,]*", bare) else None
    if not total_text:
        errors.append("Total is empty. Type the amount paid, for example 123,50.")
    elif amount is None:
        errors.append(f"Total '{total_text}' is not a positive amount. "
                      "Type a number, for example 123,50 or 1.234,50.")
    elif amount <= 0:
        errors.append("Total must be greater than 0.")

    if errors:
        return None, errors
    return {"vendor": vendor, "receipt_date": iso, "total": amount}, []
