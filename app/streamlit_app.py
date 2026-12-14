"""Streamlit interface. Owned by app-agent. Calls src/ only; no AI logic here.

Run from the project root:  streamlit run app/streamlit_app.py

How Streamlit works: the whole script runs again from top to bottom after every
click. That is why the slow OCR result is cached (see cached_ocr).
"""
import hashlib
import os
import sys
from datetime import date
from pathlib import Path

# Make "import src..." work: add the project root to Python's search path.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import altair as alt
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps

from src import storage
from src.extract import extract_fields
from src.preprocess import load_image_pages
from src.validate import validate_receipt

UPLOAD_DIR = Path(os.environ.get("FATOURA_UPLOADS") or ROOT / "data" / "app" / "uploads")
ALLOWED_TYPES = ["jpg", "jpeg", "png", "pdf"]
CURRENCIES = ["MAD", "EUR", "USD"]


# ------------------------------------------------------------------- helpers

@st.cache_data(show_spinner=False)
def cached_ocr(file_hash, _image_path):
    """OCR once per file. The cache key is file_hash (names starting with _ are ignored)."""
    from src.ocr import run_ocr  # imported late: PaddleOCR is heavy
    return run_ocr(_image_path)


def save_upload(data, original_name):
    """Store the upload as <sha256>.<ext>. The user's file name is never used in a path."""
    file_hash = hashlib.sha256(data).hexdigest()
    extension = Path(original_name).suffix.lower().lstrip(".")
    if extension not in ALLOWED_TYPES:
        raise ValueError("Unsupported file type. Use JPG, PNG or PDF.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / f"{file_hash}.{extension}"
    if not path.exists():
        path.write_bytes(data)
    return file_hash, path


def open_for_display(image_path):
    """Open an image and apply the rotation stored by phone cameras."""
    with Image.open(image_path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def plain(text):
    """Escape characters that Streamlit would read as Markdown formatting."""
    return "".join("\\" + c if c in "\\`*_[]<>#$~|:" else c for c in str(text))


def csv_bytes(table):
    """CSV file content. A text starting with = + - @ gets a ' so Excel will not run it."""
    safe = table.copy()
    for column in ["file_name", "vendor", "raw_vendor", "raw_date", "raw_total"]:
        safe[column] = safe[column].map(
            lambda v: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v)
    return safe.to_csv(index=False).encode("utf-8-sig")  # utf-8-sig: Excel reads accents


# ------------------------------------------------------------------ Scan tab

def scan_tab():
    uploaded = st.file_uploader("Receipt or invoice (JPG, PNG, PDF)", type=ALLOWED_TYPES)
    if uploaded is None:
        st.info("Upload a file to start.")
        return

    try:
        file_hash, path = save_upload(uploaded.getvalue(), uploaded.name)
        pages = load_image_pages(path)
        image = open_for_display(pages[0])
    except (ValueError, OSError, Image.DecompressionBombError) as error:
        st.error(f"Cannot open this file: {error}")
        return

    if len(pages) > 1:
        st.warning(f"This PDF has {len(pages)} pages. Only the first page is processed for now.")

    lines = []
    try:
        with st.spinner("Reading the text (OCR). This can take 2-3 minutes on CPU "
                        "for large scans..."):
            lines = cached_ocr(file_hash, pages[0])
    except Exception as error:  # OCR failed: the user can still type the fields
        st.error(f"OCR failed: {error}. You can still fill in the fields by hand.")
    found = extract_fields(lines)

    left, right = st.columns(2)
    with left:
        st.image(image, width="stretch")

    with right:
        duplicate_box = st.empty()  # filled after saving, so it is up to date
        with st.form(f"fields_{file_hash}"):
            values = {}
            for field, label, hint in [("vendor", "Vendor", None),
                                       ("date", "Date", "day/month/year"),
                                       ("total", "Total", "for example 123,50")]:
                # One widget key per file, so a new file starts with its own values.
                values[field] = st.text_input(label, value=found[field] or "",
                                              placeholder=hint, key=f"{field}_{file_hash}")
                st.caption(f"Machine found: {plain(found[field])}" if found[field]
                           else "Machine found: nothing")
            currency = st.selectbox("Currency", CURRENCIES, key=f"currency_{file_hash}")
            submitted = st.form_submit_button("Save", type="primary")

        if submitted:
            clean, errors = validate_receipt(values["vendor"], values["date"], values["total"])
            if errors:
                for message in errors:
                    st.error(plain(message))
            else:
                new_id = storage.save_receipt(
                    clean["vendor"], clean["receipt_date"], clean["total"],
                    currency=currency, file_name=uploaded.name, file_sha256=file_hash,
                    image_path=path, raw_vendor=found["vendor"], raw_date=found["date"],
                    raw_total=found["total"])
                st.success(f"Saved receipt #{new_id}: date {clean['receipt_date']}, "
                           f"total {clean['total']:,.2f} {currency}.")

        duplicates = storage.find_by_hash(file_hash)
        if duplicates:
            ids = ", ".join(f"#{row['id']}" for row in duplicates)
            duplicate_box.warning(f"This file is already saved (receipt {ids}). "
                                  "Saving again creates a duplicate.")

    with st.expander("Raw OCR text"):
        if lines:
            st.dataframe(pd.DataFrame(lines)[["text", "confidence"]], hide_index=True)
        else:
            st.write("No text was read.")


# ------------------------------------------------------------- Dashboard tab

def ask_delete(receipt_id):
    st.session_state["confirm_delete"] = receipt_id


def do_delete(receipt_id):
    storage.delete_receipt(receipt_id)
    st.session_state.pop("confirm_delete", None)


def cancel_delete():
    st.session_state.pop("confirm_delete", None)


def dashboard_tab():
    receipts = storage.list_receipts()
    if receipts.empty:
        st.info("No receipts saved yet. Save one in the Scan tab.")
        return

    # --- date filter
    dates = pd.to_datetime(receipts["receipt_date"]).dt.date
    first, last = dates.min(), dates.max()
    limits = {"min_value": min(first, date(1990, 1, 1)), "max_value": max(last, date.today())}
    col_from, col_to = st.columns(2)
    start = col_from.date_input("From", value=first, format="DD/MM/YYYY", **limits)
    end = col_to.date_input("To", value=last, format="DD/MM/YYYY", **limits)
    if start > end:
        st.error("'From' must be before 'To'.")
        return
    shown = receipts[(dates >= start) & (dates <= end)]
    if shown.empty:
        st.info("No receipts in this date range.")
        return

    # --- totals and charts (amounts in different currencies are never added together)
    currencies = sorted(shown["currency"].unique())
    currency = currencies[0]
    if len(currencies) > 1:
        currency = st.selectbox("Currency for totals and charts", currencies)
    money = shown[shown["currency"] == currency]

    col_total, col_count = st.columns(2)
    col_total.metric("Total spent", f"{money['total'].sum():,.2f} {currency}")
    col_count.metric("Receipts", len(money))

    st.subheader("Spending per month")
    months = pd.to_datetime(money["receipt_date"]).dt.to_period("M")
    per_month = money.groupby(months)["total"].sum()
    every_month = pd.period_range(months.min(), months.max(), freq="M")
    per_month = per_month.reindex(every_month, fill_value=0)  # months with nothing = 0
    per_month.index = per_month.index.astype(str)
    # st.altair_chart, not st.bar_chart: bar_chart zooms on mouse wheel and blocks page scrolling.
    st.altair_chart(
        alt.Chart(per_month.rename_axis("Month").reset_index(name="Total"))
        .mark_bar()
        .encode(x=alt.X("Month:N", axis=alt.Axis(labelAngle=0)), y="Total:Q",
                tooltip=["Month", "Total"]),
        width="stretch",
    )

    st.subheader("Top vendors")
    names = money["vendor"].str.upper().str.strip()  # "Atlas" and "ATLAS" are one vendor
    top = money.groupby(names)["total"].sum().nlargest(10)
    st.altair_chart(
        alt.Chart(top.rename_axis("Vendor").reset_index(name="Total"))
        .mark_bar()
        .encode(x="Total:Q", y=alt.Y("Vendor:N", sort="-x"), tooltip=["Vendor", "Total"]),
        width="stretch",
    )

    # --- table and export
    st.subheader("Saved receipts")
    st.dataframe(shown[["id", "receipt_date", "vendor", "total", "currency",
                        "file_name", "created_at"]], hide_index=True)
    st.download_button("Export CSV", csv_bytes(shown), file_name="receipts.csv", mime="text/csv")

    # --- delete, in two clicks
    st.subheader("Delete a receipt")
    labels = {row.id: f"#{row.id} - {row.receipt_date} - {row.vendor} - "
                      f"{row.total:,.2f} {row.currency}" for row in shown.itertuples()}
    chosen = st.selectbox("Receipt", list(labels), format_func=labels.get)
    st.button("Delete", on_click=ask_delete, args=(chosen,))
    pending = st.session_state.get("confirm_delete")
    if pending in labels:
        st.warning(f"Delete receipt {plain(labels[pending])}? This cannot be undone. "
                   "The uploaded file stays on disk.")
        col_yes, col_no = st.columns(2)
        col_yes.button("Yes, delete", on_click=do_delete, args=(pending,), type="primary")
        col_no.button("Cancel", on_click=cancel_delete)


# ---------------------------------------------------------------------- page

st.set_page_config(page_title="FatouraAI", layout="wide")
st.title("FatouraAI")
scan, dashboard = st.tabs(["Scan", "Dashboard"])
with scan:
    scan_tab()
with dashboard:
    dashboard_tab()
