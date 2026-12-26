# Receipt and Invoice Scanner

Upload a receipt or invoice (JPG, PNG, PDF). The app extracts vendor, date and total, lets you correct them, saves them, and shows spending charts.

**Phase 1:** Python + Streamlit + SQLite. AI code lives in `src/` (no Streamlit inside) so phase 2 (FastAPI + Next.js) needs no rewrite.

## Setup (Windows)
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run the app
From the project root:
```powershell
.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```
Then open http://localhost:8501. Stop it with Ctrl+C.

- **Scan:** upload a receipt, check the fields next to the image, correct them, press Save. Reading the text can take 2-3 minutes on CPU for large scans. Only the first page of a PDF is processed for now.
- **Dashboard:** saved receipts, totals, charts, date filter, CSV export, delete.
- Everything stays on your computer: files and the SQLite database are in `data/app/` (ignored by Git), the app only listens on `localhost`, and Streamlit usage statistics are off. Deleting a receipt keeps the uploaded file.
- To use another database file, set the `FATOURA_DB` environment variable.

Tests: `.venv\Scripts\python.exe -m pytest tests/test_storage.py tests/test_validate.py tests/test_app.py -q`

## Run the API
Phase 2 backend (FastAPI), described in `docs/API.md`. From the project root:
```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000
```
Check it at http://localhost:8000/api/health (interactive docs: http://localhost:8000/docs). It only listens on your computer. Stop it with Ctrl+C.

Without configuration it uses SQLite (`data/app/api.db`). To use PostgreSQL:
1. Create the database: `createdb -U postgres fatoura`, or in pgAdmin: right-click Databases, Create, Database, name `fatoura`.
2. Copy `.env.example` to `.env` and set `DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/fatoura` with your own user and password (URL-encode special characters, for example `@` as `%40`). `.env` is ignored by Git.
3. Start the API. Tables are created on startup, and `/api/health` shows `"database": "postgresql"`.

The API database is separate from the Streamlit one (`data/app/receipts.db`). Scan progress and the OCR cache are kept in memory and reset when the API restarts.

Tests (OCR faked): `.venv\Scripts\python.exe -m pytest tests/test_api.py -q`

## Licenses
| Item | License |
|---|---|
| Streamlit | Apache-2.0 |
| pypdfium2 | BSD-3-Clause / Apache-2.0 (plus dependency licenses) |
| PaddleOCR | Apache-2.0 (to confirm at install) |
| Datasets (SROIE / CORD) | To check at milestone 2 |
| LayoutLMv3 base model (`microsoft/layoutlmv3-base`) | CC BY-NC-SA 4.0 (non-commercial, share-alike): fine for study and a portfolio, not for a commercial product. Fine-tuned weights inherit it. |

## Results
None yet. Every number here will come from code that ran.
