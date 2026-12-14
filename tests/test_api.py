"""API tests. Temporary database and upload folder; OCR is faked (PaddleOCR never loads)."""
import io
import time

import pytest
from fastapi.testclient import TestClient

from api import db
from api.main import MAX_BYTES, app
from src import ocr


def _line(text, y):
    return {"text": text, "confidence": 0.99,
            "box": [[30, y], [400, y], [400, y + 30], [30, y + 30]]}


FAKE_LINES = [_line("SUPERMARCHE ATLAS", 40), _line("Date: 15/03/2024", 150),
              _line("TOTAL 123.50 MAD", 370)]
PNG = b"\x89PNG\r\n\x1a\n" + b"fake image bytes"
JPG = b"\xff\xd8\xff" + b"other fake image"


@pytest.fixture
def ocr_calls(monkeypatch):
    calls = []

    def fake_run_ocr(image_path):
        calls.append(image_path)
        return FAKE_LINES

    monkeypatch.setattr(ocr, "run_ocr", fake_run_ocr)
    return calls


@pytest.fixture
def client(tmp_path, monkeypatch, ocr_calls):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    monkeypatch.setenv("FATOURA_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("FATOURA_OCR_INPROCESS", "1")
    with TestClient(app) as test_client:  # "with" runs the startup code
        yield test_client


def wait_for(client, scan_id):
    for _ in range(200):
        scan = client.get(f"/api/scans/{scan_id}").json()
        if scan["status"] in ("done", "error"):
            return scan
        time.sleep(0.02)
    raise AssertionError("scan never finished")


def upload(client, content=PNG, name="receipt.png"):
    response = client.post("/api/scans", files={"file": (name, content)})
    assert response.status_code == 202, response.text
    return wait_for(client, response.json()["id"])


def save(client, scan_id, **changes):
    body = {"scanId": scan_id, "vendor": "Supermarche Atlas", "date": "15/03/2024",
            "total": "123,50", "currency": "MAD"} | changes
    return client.post("/api/receipts", json=body)


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True, "database": "sqlite"}


def test_scan_and_cache(client, ocr_calls, tmp_path):
    scan = upload(client)
    assert scan["status"] == "done" and scan["error"] is None
    assert scan["fields"]["total"] == "123.50"
    assert scan["fields"]["date"] == "15/03/2024"
    assert scan["pageCount"] == 1 and scan["duplicateOf"] == []
    assert len(scan["ocrLines"]) == 3
    assert client.get(scan["imageUrl"]).content == PNG
    assert upload(client)["status"] == "done"
    assert len(ocr_calls) == 1  # second upload of the same file used the cache


def test_client_file_name_never_used_as_path(client, tmp_path):
    scan = upload(client, name="../../evil.exe")
    assert scan["fileName"] == "evil.exe"
    sha = scan["imageUrl"].rsplit("/", 1)[1]
    assert [p.name for p in (tmp_path / "uploads").iterdir()] == [f"{sha}.png"]


@pytest.mark.parametrize("content", [b"hello", b"", b"%PDF-broken",
                                     PNG + b"0" * MAX_BYTES])
def test_bad_uploads(client, content, tmp_path):
    response = client.post("/api/scans", files={"file": ("a.png", content)})
    assert response.status_code == 400 and response.json()["errors"]
    assert not list((tmp_path / "uploads").glob("*"))


def test_upload_without_file(client):
    response = client.post("/api/scans")
    assert response.status_code == 400 and response.json()["errors"]


def test_pdf(client):
    from PIL import Image
    buffer = io.BytesIO()
    pages = [Image.new("RGB", (200, 300), "white") for _ in range(2)]
    pages[0].save(buffer, "PDF", save_all=True, append_images=pages[1:])
    scan = upload(client, buffer.getvalue(), "two.pdf")
    assert scan["pageCount"] == 2
    image = client.get(scan["imageUrl"])
    assert image.headers["content-type"] == "image/png" and image.content.startswith(b"\x89PNG")


def test_ocr_error(client, monkeypatch):
    def broken(path):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr(ocr, "run_ocr", broken)
    scan = upload(client, JPG, "a.jpg")
    assert scan["status"] == "error" and "secret" not in scan["error"]
    assert save(client, scan["id"]).status_code == 201  # typing by hand still works


@pytest.mark.parametrize("url", ["/api/files/abc", "/api/files/" + "g" * 64,
                                 "/api/files/" + "a" * 64, "/api/files/..%2F..%2F.env",
                                 "/api/scans/unknown"])
def test_not_found(client, url):
    assert client.get(url).status_code == 404


def test_save_list_delete(client):
    scan = upload(client)
    response = save(client, scan["id"])
    assert response.status_code == 201
    receipt = response.json()
    assert receipt["total"] == 123.5 and receipt["date"] == "2024-03-15"
    assert receipt["imageUrl"] == scan["imageUrl"]
    second = save(client, scan["id"], vendor="Other").json()
    assert [r["id"] for r in client.get("/api/receipts").json()] == [second["id"], receipt["id"]]
    assert upload(client)["duplicateOf"] == [receipt["id"], second["id"]]
    assert client.delete(f"/api/receipts/{receipt['id']}").status_code == 204
    assert client.delete(f"/api/receipts/{receipt['id']}").status_code == 404
    assert client.delete("/api/receipts/99999999999999999999").status_code == 404
    assert len(client.get("/api/receipts").json()) == 1


@pytest.mark.parametrize("changes", [
    {"vendor": " "}, {"date": "32/13/2024"}, {"total": "-5"}, {"total": "9" * 20},
    {"currency": "GBP"}, {"scanId": "unknown"}, {"total": 12},
])
def test_save_rejects(client, changes):
    scan = upload(client)
    response = save(client, scan["id"], **changes)
    assert response.status_code == 422 and response.json()["errors"]
    assert client.get("/api/receipts").json() == []


def test_stats(client):
    empty = client.get("/api/stats").json()
    assert empty == {"currency": "MAD", "currencies": [], "total": 0, "count": 0,
                     "perMonth": [], "topVendors": [],
                     "untouched": {"vendor": None, "date": None, "total": None}}
    scan = upload(client)
    save(client, scan["id"])  # everything kept
    save(client, scan["id"], vendor="Cafe", date="02/04/2024", total="10")  # all changed
    save(client, scan["id"], currency="EUR", total="7")
    stats = client.get("/api/stats").json()
    assert stats["currencies"] == ["EUR", "MAD"]
    assert stats["total"] == 133.5 and stats["count"] == 2  # EUR not added
    assert stats["perMonth"] == [{"month": "2024-03", "total": 123.5},
                                 {"month": "2024-04", "total": 10}]
    assert stats["topVendors"][0] == {"vendor": "Supermarche Atlas", "total": 123.5}
    assert stats["untouched"] == {"vendor": 0.5, "date": 0.5, "total": 0.5}
    april = client.get("/api/stats?from=2024-04-01&to=2024-04-30").json()
    assert april["total"] == 10 and april["count"] == 1
    assert client.get("/api/stats?currency=EUR").json()["total"] == 7
    assert client.get("/api/stats?from=yesterday").status_code == 422


def test_cors(client):
    for origin in ("http://localhost:9900", "http://127.0.0.1:9900"):
        response = client.get("/api/health", headers={"Origin": origin})
        assert response.headers["access-control-allow-origin"] == origin
    other = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


@pytest.mark.parametrize("url", ["postgresql://u:p@localhost:5432/x",
                                 "postgres://u:p@localhost:5432/x",
                                 "postgresql+psycopg2://u:p@localhost:5432/x"])
def test_postgres_urls_use_psycopg3(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    assert db.database_url() == "postgresql+psycopg://u:p@localhost:5432/x"


def test_url_from_env_file_and_default(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(db, "ENV_FILE", tmp_path / ".env")
    assert db.database_url().endswith("/data/app/api.db")
    (tmp_path / ".env").write_text('DATABASE_URL="sqlite:///x.db"\n', encoding="utf-8")
    assert db.database_url() == "sqlite:///x.db"


def test_database_error_hides_password(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:topsecret@localhost:notaport/x")
    with pytest.raises(RuntimeError) as error:
        db.open_database()
    assert "topsecret" not in str(error.value) and error.value.__suppress_context__
