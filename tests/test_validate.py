"""Tests for src/validate.py (made-up values only)."""
from datetime import date

import pytest

from src.validate import validate_receipt

TODAY = date(2025, 1, 10)


def test_good_input_is_cleaned():
    clean, errors = validate_receipt("  Shop   A ", "15/03/2024", "19 000,00", today=TODAY)
    assert errors == []
    assert clean == {"vendor": "Shop A", "receipt_date": "2024-03-15", "total": 19000.0}


@pytest.mark.parametrize("text, value", [("1.234,50", 1234.5), ("123.50 MAD", 123.5),
                                         ("12 DH", 12.0), ("19 000,00", 19000.0)])
def test_total_formats(text, value):
    clean, _ = validate_receipt("A", "2024-03-15", text, today=TODAY)
    assert clean["total"] == value


@pytest.mark.parametrize("total", ["", None, "abc", "0", "0,00", "-5", "12abc", "1 x 2"])
def test_bad_total(total):
    clean, errors = validate_receipt("A", "15/03/2024", total, today=TODAY)
    assert clean is None and len(errors) == 1 and "Total" in errors[0]


@pytest.mark.parametrize("day", ["", None, "31/02/2024", "hello", "11/01/2025"])
def test_bad_date(day):
    clean, errors = validate_receipt("A", day, "10", today=TODAY)
    assert clean is None and len(errors) == 1 and "Date" in errors[0]


def test_today_is_allowed():
    clean, _ = validate_receipt("A", "10/01/2025", "10", today=TODAY)
    assert clean["receipt_date"] == "2025-01-10"


def test_all_errors_are_reported_together():
    clean, errors = validate_receipt("   ", "", "", today=TODAY)
    assert clean is None and len(errors) == 3
