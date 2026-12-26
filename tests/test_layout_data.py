"""Small tests for src/layout_data.py on made-up OCR lines (no real receipts)."""
import sys

sys.path.insert(0, ".")
from src.layout_data import build_receipt, split_line_words


def line(text, x0, y0, x1, y1):
    return {"text": text, "confidence": 0.9, "box": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


def test_word_boxes_share_the_line_by_characters():
    out = split_line_words("AB CDEF", [[0, 0], [700, 0], [700, 50], [0, 50]], 1000, 100)
    assert [w for w, _ in out] == ["AB", "CDEF"]
    assert out[0][1] == [0, 0, 200, 500]
    assert out[1][1] == [300, 0, 700, 500]


def test_vendor_over_two_lines():
    lines = [line("Big Shop", 10, 10, 200, 40), line("S.D.N. BHD", 10, 45, 200, 70),
             line("TOTAL 5.00", 10, 300, 200, 330)]
    r = build_receipt("t1", lines, 400, 400, {"vendor": "BIG SHOP SDN BHD", "date": "", "total": "5.00"})
    assert r["labels"][:5] == ["B-VENDOR", "I-VENDOR", "I-VENDOR", "I-VENDOR", "O"]
    assert r["found"]["vendor"] is True


def test_total_is_taken_from_the_total_line():
    lines = [line("Cash 12.50", 10, 10, 200, 40), line("Item 12.50", 10, 50, 200, 80),
             line("TOTAL", 10, 300, 100, 330), line("12.50", 150, 300, 200, 330)]
    r = build_receipt("t2", lines, 400, 400, {"vendor": "", "date": "", "total": "12.50"})
    tagged = [w for w, tag in zip(r["words"], r["labels"]) if tag == "B-TOTAL"]
    assert tagged == ["12.50"]
    assert r["labels"][-1] == "B-TOTAL" and r["labels"][1] == "O" and r["labels"][3] == "O"


def test_date_matches_by_digits():
    lines = [line("Date: 05 FEB 2018", 10, 10, 300, 40)]
    r = build_receipt("t3", lines, 400, 400, {"vendor": "", "date": "05/02/2018", "total": ""})
    assert r["labels"] == ["O", "B-DATE", "I-DATE", "I-DATE"]


def test_unmatched_field_is_counted_and_left_as_o():
    lines = [line("SOME SHOP", 10, 10, 200, 40), line("TOTAL 9.00", 10, 300, 200, 330)]
    r = build_receipt("t4", lines, 400, 400, {"vendor": "OTHER NAME", "date": "01/01/2020", "total": "9.00"})
    assert r["found"] == {"vendor": False, "date": False, "total": True}
    assert "B-VENDOR" not in r["labels"] and "B-DATE" not in r["labels"]
