# FatouraAI HTTP API (contract between api/ and web/)

Base URL: http://localhost:8000. JSON in camelCase. Local use only (binds 127.0.0.1).
CORS allows http://localhost:9900 and http://127.0.0.1:9900.

| Method | Path | Request | Response |
|---|---|---|---|
| GET | /api/health | | `{ "ok": true, "database": "sqlite" \| "postgresql" }` |
| POST | /api/scans | multipart field `file` (JPG, PNG, PDF, max 20 MB) | 202 `Scan`; 400 `{ "errors": [string] }` |
| GET | /api/scans/{id} | | `Scan`; 404 |
| GET | /api/files/{sha256} | | the image (first page for PDF); 404 |
| POST | /api/receipts | `{ scanId, vendor, date, total, currency }` (strings; currency MAD, EUR or USD) | 201 `Receipt`; 422 `{ "errors": [string] }` |
| GET | /api/receipts | | `Receipt[]`, newest first |
| DELETE | /api/receipts/{id} | | 204; 404 |
| GET | /api/stats?from=YYYY-MM-DD&to=YYYY-MM-DD&currency=MAD | all optional | `Stats` |

```ts
type Scan = {
  id: string
  status: "queued" | "processing" | "done" | "error"
  error: string | null
  fileName: string
  imageUrl: string
  pageCount: number
  fields: { vendor: string | null; date: string | null; total: string | null } | null
  ocrLines: { text: string; confidence: number; box: number[][] }[]
  duplicateOf: number[]
}
type Receipt = {
  id: number; createdAt: string; fileName: string; vendor: string
  date: string; total: number; currency: string; imageUrl: string | null
}
type Stats = {
  currency: string; currencies: string[]; total: number; count: number
  perMonth: { month: string; total: number }[]
  topVendors: { vendor: string; total: number }[]
  untouched: { vendor: number | null; date: number | null; total: number | null }
}
```

`imageUrl` is a path such as `/api/files/<sha>`; the web app prefixes the base URL.
`untouched` is the share (0 to 1) of saved receipts where the user kept the machine's value.
`currency` defaults to MAD; `currencies` lists those present. Amounts are never added across currencies.
OCR takes 30 s to 3 min on CPU: POST returns at once, the client polls GET /api/scans/{id}.
