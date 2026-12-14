"""SQLite storage for saved receipts. Owned by app-agent.

SQLite is a database in one single file; Python can use it with no server.
No Streamlit code here, so phase 2 can reuse (or replace) this module.

Every query uses "?" placeholders (parameterised queries): the values are sent
separately from the SQL text, so a vendor name can never be run as SQL.
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "app" / "receipts.db"  # data/ is ignored by Git

COLUMNS = ["id", "created_at", "file_name", "file_sha256", "image_path",
           "vendor", "receipt_date", "total", "currency",
           "raw_vendor", "raw_date", "raw_total"]

# raw_* = what the machine extracted, before the user corrected it.
# Comparing raw_* with vendor/receipt_date/total later shows how often we are wrong.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,
    file_name    TEXT,
    file_sha256  TEXT,
    image_path   TEXT,
    vendor       TEXT NOT NULL,
    receipt_date TEXT NOT NULL,
    total        REAL NOT NULL,
    currency     TEXT NOT NULL DEFAULT 'MAD',
    raw_vendor   TEXT,
    raw_date     TEXT,
    raw_total    TEXT
)
"""


def get_db_path(db_path=None):
    """Which database file to use: the argument, else FATOURA_DB, else the default."""
    return Path(db_path or os.environ.get("FATOURA_DB") or DEFAULT_DB)


@contextmanager
def _connect(db_path=None):
    """Open the database (creating file and table if needed), commit, then close."""
    path = get_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        with conn:  # commits on success, rolls back on error
            conn.execute(_SCHEMA)
            yield conn
    finally:
        conn.close()


def init_db(db_path=None):
    """Create the database and table if they do not exist. Returns the file path."""
    with _connect(db_path):
        pass
    return get_db_path(db_path)


def save_receipt(vendor, receipt_date, total, *, currency="MAD", file_name=None,
                 file_sha256=None, image_path=None, raw_vendor=None, raw_date=None,
                 raw_total=None, db_path=None):
    """Insert one receipt and return its id. Check the values first (src/validate.py)."""
    values = (datetime.now().isoformat(timespec="seconds"), file_name, file_sha256,
              None if image_path is None else str(image_path),
              vendor, str(receipt_date), float(total), currency,
              raw_vendor, raw_date, raw_total)
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO receipts (created_at, file_name, file_sha256, image_path, "
            "vendor, receipt_date, total, currency, raw_vendor, raw_date, raw_total) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", values)
        return cursor.lastrowid


def list_receipts(db_path=None):
    """All receipts as a pandas DataFrame, most recent receipt date first."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            f"SELECT {', '.join(COLUMNS)} FROM receipts "  # fixed column names only
            "ORDER BY receipt_date DESC, id DESC").fetchall()
    return pd.DataFrame(rows, columns=COLUMNS)


def delete_receipt(receipt_id, db_path=None):
    """Delete one receipt. Returns True if a row was removed. The image file is kept."""
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM receipts WHERE id = ?", (int(receipt_id),))
        return cursor.rowcount > 0


def find_by_hash(file_sha256, db_path=None):
    """Receipts already saved from the same file (list of dicts, empty if none)."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            f"SELECT {', '.join(COLUMNS)} FROM receipts WHERE file_sha256 = ? ORDER BY id",
            (file_sha256,)).fetchall()
    return [dict(zip(COLUMNS, row)) for row in rows]
