"""HTTP API of FatouraAI. The contract is docs/API.md.

Run from the project root:  uvicorn api.main:app --port 8000
"""
import hashlib
import os
import re
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy import select

from api.db import ROOT, Receipt, ReceiptItem, open_database
from api.jobs import Job, JobQueue
from src.evaluate import normalize_date, normalize_total, normalize_vendor
from src.preprocess import load_image_pages
from src.validate import validate_receipt

MAX_BYTES = 20 * 1024 * 1024
MAX_TOTAL = 1e12  # the database column cannot hold more
CURRENCIES = ("MAD", "EUR", "USD")
TOP_VENDORS = 5
MAX_ITEMS = 200
# The first bytes of a file tell its real type ("magic bytes"); names can lie.
MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png", b"%PDF-": "pdf"}

_pdf_lock = threading.Lock()  # the PDF library must not run in two threads at once


def upload_dir():
    return Path(os.environ.get("FATOURA_UPLOADS") or ROOT / "data" / "app" / "uploads")


@asynccontextmanager
async def lifespan(app):
    """Runs once at startup (before yield) and once at shutdown (after yield)."""
    engine, app.state.Session = open_database()
    app.state.database = engine.dialect.name
    app.state.jobs = JobQueue()
    app.state.jobs.start()
    yield
    app.state.jobs.stop()
    engine.dispose()


app = FastAPI(title="FatouraAI API", lifespan=lifespan)
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:9900", "http://127.0.0.1:9900"],
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])


@app.middleware("http")
async def close_connection(request: Request, call_next):
    """Use a new connection for every request (cheap on localhost).

    OCR can freeze Python for several seconds. The server then closed idle
    connections just as the browser reused them, and a status poll failed.
    """
    response = await call_next(request)
    response.headers["Connection"] = "close"
    return response


def errors_response(status, errors):
    return JSONResponse({"errors": errors}, status_code=status)


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, error: RequestValidationError):
    """Malformed requests use the same {"errors": [...]} shape as our own checks."""
    errors = [f"{'.'.join(str(part) for part in e['loc'][1:]) or 'body'}: {e['msg']}"
              for e in error.errors()]
    is_upload = request.url.path == "/api/scans"
    return errors_response(400 if is_upload else 422, errors)


# ------------------------------------------------------------------ helpers

def image_file(sha256):
    """The image to show for an uploaded file, or None. sha256 must be checked."""
    folder = upload_dir()
    if (folder / f"{sha256}.pdf").is_file():
        candidates = [folder / f"{sha256}_page1.png"]
    else:
        candidates = [folder / f"{sha256}.jpg", folder / f"{sha256}.png"]
    return next((path for path in candidates if path.is_file()), None)


def scan_details_json(details):
    """The machine's details in camelCase. A scan without them (older, or the readers failed) gives None."""
    if not isinstance(details, dict):
        return None
    items = [{"description": item.get("description"), "qty": item.get("qty"),
              "unitPrice": item.get("unit_price"), "amount": item.get("amount")}
             for item in details.get("items") or []]
    return {"ht": details.get("ht"), "tva": details.get("tva"), "tvaRate": details.get("tva_rate"),
            "ttc": details.get("ttc"), "ice": details.get("ice"),
            "invoiceNo": details.get("invoice_no"), "phone": details.get("phone"),
            "items": items, "warnings": list(details.get("warnings") or [])}


def scan_json(job):
    status = job.status  # read first: results are complete once it says "done"
    with app.state.Session() as session:
        duplicates = session.scalars(
            select(Receipt.id).where(Receipt.file_sha256 == job.sha256).order_by(Receipt.id)).all()
    return {"id": job.id, "status": status, "error": job.error, "fileName": job.file_name,
            "imageUrl": f"/api/files/{job.sha256}", "pageCount": job.page_count,
            "fields": ({**job.fields, "details": scan_details_json(job.fields.get("details"))}
                       if status == "done" and job.fields else None),
            "ocrLines": job.ocr_lines if status == "done" else [],
            "duplicateOf": list(duplicates)}


def receipt_json(receipt):
    sha = receipt.file_sha256
    return {"id": receipt.id, "createdAt": receipt.created_at.isoformat(timespec="seconds"),
            "fileName": receipt.file_name or "", "vendor": receipt.vendor,
            "date": receipt.receipt_date.isoformat(), "total": receipt.total,
            "currency": receipt.currency,
            "imageUrl": f"/api/files/{sha}" if sha and image_file(sha) else None,
            "details": {"ht": receipt.ht, "tva": receipt.tva, "tvaRate": receipt.tva_rate,
                        "ttc": receipt.ttc, "ice": receipt.ice, "invoiceNo": receipt.invoice_no,
                        "phone": receipt.phone,
                        "items": [{"description": item.description, "qty": item.qty,
                                   "unitPrice": item.unit_price, "amount": item.amount}
                                  for item in receipt.items]}}


# ------------------------------------------------------------------ routes
# Plain "def" (not "async def"): FastAPI runs them in threads, so file and
# database work does not block the server.

@app.get("/api/health")
def health():
    return {"ok": True, "database": app.state.database}


@app.post("/api/scans", status_code=202)
def create_scan(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)  # never read more than the limit
    if len(data) > MAX_BYTES:
        return errors_response(400, ["The file is larger than 20 MB."])
    extension = next((ext for magic, ext in MAGIC.items() if data.startswith(magic)), None)
    if extension is None:
        return errors_response(400, ["Only JPG, PNG and PDF files are accepted."])

    # The file is stored under its hash, never under the name the client sent.
    sha256 = hashlib.sha256(data).hexdigest()
    folder = upload_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha256}.{extension}"
    is_new = not path.exists()
    if is_new:  # write to a temporary name first, so a half-written file is never used
        temporary = folder / f"{uuid.uuid4().hex}.tmp"
        temporary.write_bytes(data)
        os.replace(temporary, path)
    try:
        with _pdf_lock:
            pages = load_image_pages(path)
    except Exception:
        if is_new:
            path.unlink(missing_ok=True)
        return errors_response(400, ["Cannot read this file. Is the PDF damaged or protected?"])

    # The client's name is kept only to display it.
    name = re.split(r"[\\/]", (file.filename or "").replace("\x00", ""))[-1][:255]
    job = app.state.jobs.submit(Job(sha256=sha256, file_name=name or f"receipt.{extension}",
                                    image_path=pages[0], page_count=len(pages)))
    return scan_json(job)


@app.get("/api/scans/{scan_id}")
def read_scan(scan_id: str):
    job = app.state.jobs.get(scan_id)
    if job is None:
        raise HTTPException(404, "Scan not found.")
    return scan_json(job)


@app.get("/api/files/{sha256}")
def read_file(sha256: str):
    # Only 64 hex characters: no "..", "/" or other path tricks can get through.
    path = image_file(sha256.lower()) if re.fullmatch(r"[0-9a-fA-F]{64}", sha256) else None
    if path is None:
        raise HTTPException(404, "File not found.")
    media_type = "image/jpeg" if path.suffix == ".jpg" else "image/png"
    return FileResponse(path, media_type=media_type,
                        headers={"X-Content-Type-Options": "nosniff"})


class NewItem(BaseModel):
    description: str = ""
    qty: str = ""
    unit_price: str = Field("", validation_alias=AliasChoices("unitPrice", "unit_price"))
    amount: str = ""


class NewDetails(BaseModel):
    """The optional extra fields, as typed. Empty string = not given."""
    ht: str = ""
    tva: str = ""
    tva_rate: str = Field("", validation_alias=AliasChoices("tvaRate", "tva_rate"))
    ttc: str = ""
    ice: str = ""
    invoice_no: str = Field("", validation_alias=AliasChoices("invoiceNo", "invoice_no"))
    phone: str = ""
    items: list[NewItem] = []


class NewReceipt(BaseModel):
    scanId: str
    vendor: str = ""
    date: str = ""
    total: str = ""
    currency: str = "MAD"
    details: NewDetails | None = None


_CURRENCY_WORDS = re.compile(r"MAD|DHS|DH|EUR|USD|TTC|HT|TVA|€|\$", re.IGNORECASE)


def clean_amount(label, value, errors, largest=MAX_TOTAL):
    """A typed amount as a float (0 or more), or None if empty. Problems go to `errors`.

    Same rules as the total: spaces, comma decimals and "1.234,50" are understood.
    """
    value = str(value or "").replace("\x00", "").strip()
    if not value:
        return None
    bare = re.sub(r"\s+", "", _CURRENCY_WORDS.sub("", value))
    number = normalize_total(bare) if re.fullmatch(r"\d[\d.,]*", bare) else None
    if number is None:
        errors.append(f"{label} '{value[:30]}' is not a valid amount. Type a number, for example 123,50.")
    elif number >= largest:
        errors.append(f"{label} is too large.")
    else:
        return number
    return None


def clean_text(label, value, errors, longest):
    """A typed text with single spaces, or None if empty."""
    value = " ".join(str(value or "").replace("\x00", "").split())
    if len(value) > longest:
        errors.append(f"{label} is longer than {longest} characters.")
        return None
    return value or None


def clean_details(details, errors):
    """Check and clean the typed details. Returns a dict of column values (items cleaned too)."""
    clean = {"ht": clean_amount("HT", details.ht, errors),
             "tva": clean_amount("TVA", details.tva, errors),
             "ttc": clean_amount("TTC", details.ttc, errors),
             "tva_rate": None, "ice": None}
    rate = re.sub(r"\s+", "", details.tva_rate.replace("%", ""))
    if rate:
        number = normalize_total(rate) if re.fullmatch(r"\d[\d.,]*", rate) else None
        if number is None or number > 100:
            errors.append(f"TVA rate '{details.tva_rate.strip()[:30]}' must be a number from 0 to 100.")
        else:
            clean["tva_rate"] = number
    ice = re.sub(r"\s+", "", details.ice)
    if ice and not re.fullmatch(r"\d{15}", ice):
        errors.append("ICE must be exactly 15 digits.")
    else:
        clean["ice"] = ice or None
    clean["invoice_no"] = clean_text("Invoice no.", details.invoice_no, errors, 50)
    phone = clean_text("Phone", details.phone, errors, 30)
    if phone and not re.fullmatch(r"\+?[\d ().\-/]+", phone):
        errors.append("Phone may only contain digits, spaces and + - ( ) . /")
        phone = None
    clean["phone"] = phone

    items = []
    if len(details.items) > MAX_ITEMS:
        errors.append(f"Items: at most {MAX_ITEMS} lines.")
    for number, item in enumerate(details.items[:MAX_ITEMS], start=1):
        name = f"Item {number}"
        row = {"description": clean_text(f"{name} description", item.description, errors, 300),
               "qty": clean_amount(f"{name} qty", item.qty, errors, 1e11),
               "unit_price": clean_amount(f"{name} unit price", item.unit_price, errors),
               "amount": clean_amount(f"{name} amount", item.amount, errors)}
        if any(value is not None for value in row.values()):  # empty rows are dropped
            items.append(row)
    clean["items"] = items
    return clean


@app.post("/api/receipts", status_code=201)
def create_receipt(body: NewReceipt):
    job = app.state.jobs.get(body.scanId)
    clean, errors = validate_receipt(body.vendor.replace("\x00", ""), body.date, body.total)
    if job is None:
        errors.append("Scan not found. Upload the file again.")
    elif job.status in ("queued", "processing"):
        errors.append("This scan is not finished yet.")
    if body.currency not in CURRENCIES:
        errors.append("Currency must be MAD, EUR or USD.")
    if clean and clean["total"] >= MAX_TOTAL:
        errors.append("Total is too large.")
    details = clean_details(body.details, errors) if body.details else None
    if errors:
        return errors_response(422, errors)

    raw = job.fields or {}  # empty when OCR failed and the user typed everything
    receipt = Receipt(
        created_at=datetime.now().replace(microsecond=0),
        file_name=job.file_name, file_sha256=job.sha256, image_path=job.image_path,
        vendor=clean["vendor"], receipt_date=date.fromisoformat(clean["receipt_date"]),
        total=clean["total"], currency=body.currency,
        raw_vendor=raw.get("vendor"), raw_date=raw.get("date"), raw_total=raw.get("total"))
    receipt.items = []  # set explicitly: the object is read after its session is closed
    if details:
        for column in ("ht", "tva", "tva_rate", "ttc", "ice", "invoice_no", "phone"):
            setattr(receipt, column, details[column])
        receipt.items = [ReceiptItem(position=position, **row)
                         for position, row in enumerate(details["items"], start=1)]
    with app.state.Session.begin() as session:  # commits at the end of the block
        session.add(receipt)
    return receipt_json(receipt)


@app.get("/api/receipts")
def list_receipts():
    with app.state.Session() as session:
        rows = session.scalars(
            select(Receipt).order_by(Receipt.created_at.desc(), Receipt.id.desc())).all()
    return [receipt_json(row) for row in rows]


@app.delete("/api/receipts/{receipt_id}", status_code=204)
def delete_receipt(receipt_id: int):
    """Removes the database row. The uploaded file is kept."""
    with app.state.Session.begin() as session:
        # The range check avoids an overflow error for absurdly large ids.
        receipt = session.get(Receipt, receipt_id) if 0 < receipt_id < 2**31 else None
        if receipt is None:
            raise HTTPException(404, "Receipt not found.")
        session.delete(receipt)
    return Response(status_code=204)


def share_untouched(rows):
    """For each field: share of receipts saved with the machine's value unchanged.

    Both sides are cleaned the same way first, so "12,50" and 12.5 count as equal.
    """
    if not rows:
        return {"vendor": None, "date": None, "total": None}
    kept = {
        "vendor": [normalize_vendor(r.raw_vendor) == normalize_vendor(r.vendor)
                   and r.raw_vendor is not None for r in rows],
        "date": [normalize_date(r.raw_date) == r.receipt_date.isoformat() for r in rows],
        "total": [normalize_total(r.raw_total) == round(r.total, 2) for r in rows],
    }
    return {name: sum(flags) / len(rows) for name, flags in kept.items()}


@app.get("/api/stats")
def stats(start: date | None = Query(None, alias="from"),
          end: date | None = Query(None, alias="to"),
          currency: str = "MAD"):
    query = select(Receipt).where(Receipt.currency == currency)  # never mix currencies
    if start:
        query = query.where(Receipt.receipt_date >= start)
    if end:
        query = query.where(Receipt.receipt_date <= end)
    with app.state.Session() as session:
        rows = session.scalars(query.order_by(Receipt.receipt_date, Receipt.id)).all()
        currencies = session.scalars(
            select(Receipt.currency).distinct().order_by(Receipt.currency)).all()

    months, vendors, names = {}, {}, {}
    for row in rows:
        month = row.receipt_date.strftime("%Y-%m")
        months[month] = months.get(month, 0) + row.total
        key = normalize_vendor(row.vendor) or row.vendor  # "Atlas" and "ATLAS" together
        names.setdefault(key, row.vendor)
        vendors[key] = vendors.get(key, 0) + row.total
    top = sorted(vendors.items(), key=lambda item: -item[1])[:TOP_VENDORS]

    return {"currency": currency, "currencies": list(currencies),
            "total": round(sum(row.total for row in rows), 2), "count": len(rows),
            "perMonth": [{"month": m, "total": round(t, 2)} for m, t in sorted(months.items())],
            "topVendors": [{"vendor": names[key], "total": round(t, 2)} for key, t in top],
            "untouched": share_untouched(rows)}
