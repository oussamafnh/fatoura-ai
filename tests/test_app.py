"""Tests of the Streamlit app with AppTest (no browser, no PaddleOCR).

OCR is replaced by a fake function that returns made-up lines.
"""
import sys
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import src.ocr
from src import storage
from src.preprocess import load_image_pages

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def fake_ocr(image_path):
    texts = ["SUPERMARCHE ATLAS", "Date: 15/03/2024", "TOTAL 123.50 MAD"]
    return [{"text": t, "confidence": 0.99,
             "box": [[30, 40 + 60 * i], [400, 40 + 60 * i], [400, 70 + 60 * i], [30, 70 + 60 * i]]}
            for i, t in enumerate(texts)]


@pytest.fixture(autouse=True)
def temporary_files(tmp_path, monkeypatch):
    """Never touch the real database or uploads folder."""
    monkeypatch.setenv("FATOURA_DB", str(tmp_path / "r.db"))
    monkeypatch.setenv("FATOURA_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setattr(src.ocr, "run_ocr", fake_ocr)
    st.cache_data.clear()


def run_app():
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    return app


def button(app, label):
    return next(b for b in app.button if b.label == label)


def png_bytes(tmp_path):
    from PIL import Image
    path = tmp_path / "fake.png"
    Image.new("RGB", (600, 400), "white").save(path)
    return path.read_bytes()


def test_starts_on_empty_database():
    loaded_before = "paddleocr" in sys.modules
    app = run_app()
    assert any("No receipts saved yet" in i.value for i in app.info)
    assert ("paddleocr" in sys.modules) == loaded_before


def test_dashboard_shows_saved_rows():
    storage.save_receipt("SHOP A", "2024-03-15", 100)
    storage.save_receipt("SHOP B", "2024-05-02", 50.5)
    app = run_app()
    table = app.dataframe[0].value
    assert set(table["vendor"]) == {"SHOP A", "SHOP B"}
    assert app.metric[0].value == "150.50 MAD"
    assert app.metric[1].value == "2"


def test_currencies_are_not_added_together():
    storage.save_receipt("SHOP A", "2024-03-15", 100)
    storage.save_receipt("SHOP B", "2024-03-16", 7, currency="EUR")
    app = run_app()
    assert app.metric[0].value == "7.00 EUR"


def test_delete_needs_confirmation():
    storage.save_receipt("SHOP A", "2024-03-15", 100)
    app = run_app()
    button(app, "Delete").click().run()
    assert len(storage.list_receipts()) == 1  # nothing deleted yet
    button(app, "Yes, delete").click().run()
    assert not app.exception
    assert storage.list_receipts().empty


def test_upload_correct_and_save(tmp_path):
    app = run_app()
    app.file_uploader[0].upload("../my receipt.png", png_bytes(tmp_path), "image/png").run()
    assert not app.exception
    vendor, day, total = app.text_input[:3]
    assert day.value == "15/03/2024" and total.value == "123.50"
    vendor.set_value("Atlas corrected")
    button(app, "Save").click().run()
    assert not app.exception and not app.error

    row = storage.list_receipts().iloc[0]
    assert row["vendor"] == "Atlas corrected"
    assert row["raw_vendor"] != row["vendor"]
    assert row["receipt_date"] == "2024-03-15" and row["total"] == 123.5
    # the stored file is named after its content, not after the user's file name
    stored = Path(row["image_path"])
    assert stored.parent == tmp_path / "uploads" and stored.name == row["file_sha256"] + ".png"
    assert any("already saved" in w.value for w in app.warning)


def test_invalid_input_is_not_saved(tmp_path):
    app = run_app()
    app.file_uploader[0].upload("a.png", png_bytes(tmp_path), "image/png").run()
    app.text_input[2].set_value("abc")
    button(app, "Save").click().run()
    assert app.error
    assert storage.list_receipts().empty


def test_pdf_pages_are_rendered(tmp_path):
    from PIL import Image
    pdf = tmp_path / "two.pdf"
    page = Image.new("RGB", (300, 400), "white")
    page.save(pdf, save_all=True, append_images=[page])
    pages = load_image_pages(pdf)
    assert len(pages) == 2 and all(Path(p).exists() for p in pages)

    app = run_app()
    app.file_uploader[0].upload("two.pdf", pdf.read_bytes(), "application/pdf").run()
    assert not app.exception
    assert any("2 pages" in w.value for w in app.warning)


def test_broken_file_shows_an_error_and_keeps_dashboard():
    app = run_app()
    app.file_uploader[0].upload("bad.pdf", b"not a pdf", "application/pdf").run()
    assert not app.exception
    assert app.error
    assert any("No receipts saved yet" in i.value for i in app.info)
