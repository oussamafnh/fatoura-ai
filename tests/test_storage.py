"""Tests for src/storage.py, always on a temporary database."""
from src import storage


def save(db, **changes):
    values = {"vendor": "SHOP A", "receipt_date": "2024-03-15", "total": 123.5, "db_path": db}
    values.update(changes)
    return storage.save_receipt(**values)


def test_init_creates_empty_database(tmp_path):
    db = storage.init_db(tmp_path / "sub" / "r.db")
    assert db.exists()
    table = storage.list_receipts(db)
    assert table.empty
    assert list(table.columns) == storage.COLUMNS


def test_save_and_list_keeps_raw_values(tmp_path):
    db = tmp_path / "r.db"
    new_id = save(db, raw_vendor="SH0P A", raw_date="15/03/2024", raw_total="123,50",
                  file_name="a.png", file_sha256="abc")
    row = storage.list_receipts(db).iloc[0]
    assert row["id"] == new_id
    assert row["vendor"] == "SHOP A" and row["raw_vendor"] == "SH0P A"
    assert row["total"] == 123.5 and row["currency"] == "MAD"
    assert row["raw_date"] == "15/03/2024" and row["raw_total"] == "123,50"
    assert row["created_at"]


def test_delete_removes_only_that_row(tmp_path):
    db = tmp_path / "r.db"
    first, second = save(db), save(db, vendor="SHOP B")
    assert storage.delete_receipt(first, db) is True
    assert storage.delete_receipt(first, db) is False
    assert list(storage.list_receipts(db)["id"]) == [second]


def test_find_by_hash(tmp_path):
    db = tmp_path / "r.db"
    save(db, file_sha256="aaa")
    assert len(storage.find_by_hash("aaa", db)) == 1
    assert storage.find_by_hash("bbb", db) == []


def test_text_with_sql_is_stored_as_plain_text(tmp_path):
    db = tmp_path / "r.db"
    nasty = "x'); DROP TABLE receipts; --"
    save(db, vendor=nasty)
    assert storage.list_receipts(db).iloc[0]["vendor"] == nasty


def test_path_from_environment_and_argument(tmp_path, monkeypatch):
    monkeypatch.setenv("FATOURA_DB", str(tmp_path / "env.db"))
    assert storage.get_db_path() == tmp_path / "env.db"
    assert storage.get_db_path(tmp_path / "arg.db") == tmp_path / "arg.db"
    monkeypatch.delenv("FATOURA_DB")
    assert storage.get_db_path() == storage.DEFAULT_DB
