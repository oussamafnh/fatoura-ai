# FatouraAI HTTP API (contract between api/ and web/)

Base URL: http://localhost:8000. JSON in camelCase. Local use only (binds 127.0.0.1).
CORS allows http://localhost:9900 and http://127.0.0.1:9900.

| Method | Path | Request | Response |
|---|---|---|---|
| GET | /api/health | | `{ "ok": true, "database": "sqlite" \| "postgresql" }` |
| POST | /api/scans | multipart field `file` (JPG, PNG, PDF, max 20 MB) | 202 `Scan`; 400 `{ "errors": [string] }` |
| GET | /api/scans/{id} | | `Scan`; 404 |
| GET | /api/files/{sha256} | | the image (first page for PDF); 404 |
| POST | /api/receipts | `{ scanId, vendor, date, total, currency, details? }` (strings; currency MAD, EUR or USD; `details` is optional, see `NewDetails`) | 201 `Receipt`; 422 `{ "errors": [string] }` |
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
  fields: {
    vendor: string | null; date: string | null; total: string | null
    currency: "MAD" | "EUR" | "USD" | null
    details: ScanDetails | null
  } | null
  ocrLines: { text: string; confidence: number; box: number[][] }[]
  duplicateOf: number[]
}
type ScanDetails = {            // what the machine read, strings as printed
  ht: string | null; tva: string | null; tvaRate: string | null; ttc: string | null
  ice: string | null; invoiceNo: string | null; phone: string | null
  items: { description: string | null; qty: string | null; unitPrice: string | null; amount: string | null }[]
  warnings: string[]            // short notes such as "HT + TVA differs from TTC"
}
type NewDetails = {             // all optional; strings as typed, "" = none
  ht?: string; tva?: string; tvaRate?: string; ttc?: string
  ice?: string; invoiceNo?: string; phone?: string
  items?: { description?: string; qty?: string; unitPrice?: string; amount?: string }[]
}
type Receipt = {
  id: number; createdAt: string; fileName: string; vendor: string
  date: string; total: number; currency: string; imageUrl: string | null
  details: {                    // always present; null where empty, items [] if none
    ht: number | null; tva: number | null; tvaRate: number | null; ttc: number | null
    ice: string | null; invoiceNo: string | null; phone: string | null
    items: { description: string | null; qty: number | null; unitPrice: number | null; amount: number | null }[]
  }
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

Details (HT, TVA, TTC, ICE, items):
- `fields.details` is `null` when the readers failed or the scan is older than this feature; treat it as empty. The scan itself still succeeds.
- In `NewDetails` the snake_case names `tva_rate`, `invoice_no`, `unit_price` are accepted too. A request without `details` works as before.
- Amounts (`ht`, `tva`, `ttc`, item `unitPrice` and `amount`) are cleaned like `total`: spaces, comma decimals, `1.234,50`, `125 000.000`; 0 or more, below 1e12. `qty` has up to 3 decimals. TVA rate is a number from 0 to 100 (a `%` sign is ignored).
- `ice` is digits only, exactly 15 (spaces are ignored). `invoiceNo` is at most 50 characters, `phone` at most 30 (digits, spaces and `+ - ( ) . /`).
- At most 200 items. A row with every field empty is dropped; the rest keep their order.
- Errors are collected with the others in the 422 `{ "errors": [...] }`, each starting with the field name ("ICE must be exactly 15 digits.", "Item 2 qty ... is not a valid amount.").
- Database: existing databases are upgraded at startup (missing columns on `receipts` are added with `ALTER TABLE ADD COLUMN`, the `receipt_items` table is created if missing; nothing is dropped or rewritten). Items are deleted with their receipt.
