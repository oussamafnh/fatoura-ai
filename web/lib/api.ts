import { bumpReceipts } from "./receipts-signal";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export const CURRENCIES = ["MAD", "EUR", "USD"] as const;

export type Currency = (typeof CURRENCIES)[number];

export type ScanStatus = "queued" | "processing" | "done" | "error";

export type OcrLine = { text: string; confidence: number; box: number[][] };

export type ScanItem = { description: string | null; qty: string | null; unitPrice: string | null; amount: string | null };

export type ScanDetails = {
  ht: string | null;
  tva: string | null;
  tvaRate: string | null;
  ttc: string | null;
  ice: string | null;
  invoiceNo: string | null;
  phone: string | null;
  items: ScanItem[];
  warnings: string[];
};

export type ReceiptItem = { description: string | null; qty: number | null; unitPrice: number | null; amount: number | null };

export type ReceiptDetails = {
  ht: number | null;
  tva: number | null;
  tvaRate: number | null;
  ttc: number | null;
  ice: string | null;
  invoiceNo: string | null;
  phone: string | null;
  items: ReceiptItem[];
};

export type DetailsInput = {
  ht: string;
  tva: string;
  tvaRate: string;
  ttc: string;
  ice: string;
  invoiceNo: string;
  phone: string;
  items: { description: string; qty: string; unitPrice: string; amount: string }[];
};

export type Scan = {
  id: string;
  status: ScanStatus;
  error: string | null;
  fileName: string;
  imageUrl: string;
  pageCount: number;
  fields: {
    vendor: string | null;
    date: string | null;
    total: string | null;
    currency: Currency | null;
    details?: ScanDetails | null;
  } | null;
  ocrLines: OcrLine[];
  duplicateOf: number[];
};

export type Receipt = {
  id: number;
  createdAt: string;
  fileName: string;
  vendor: string;
  date: string;
  total: number;
  currency: string;
  imageUrl: string | null;
  details?: ReceiptDetails;
};

export type Stats = {
  currency: string;
  currencies: string[];
  total: number;
  count: number;
  perMonth: { month: string; total: number }[];
  topVendors: { vendor: string; total: number }[];
  untouched: { vendor: number | null; date: number | null; total: number | null };
};

export type Health = { ok: boolean; database: "sqlite" | "postgresql" };

export type ReceiptInput = {
  scanId: string;
  vendor: string;
  date: string;
  total: string;
  currency: string;
  details?: DetailsInput;
};

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly errors: string[],
  ) {
    super(errors.join(" "));
    this.name = "ApiError";
  }
}

export class OfflineError extends Error {
  constructor() {
    super("The API is offline.");
    this.name = "OfflineError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { cache: "no-store", ...init });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new OfflineError();
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { errors?: unknown } | null;
    const errors = Array.isArray(body?.errors) ? body.errors.map(String) : [`Request failed (${response.status}).`];
    throw new ApiError(response.status, errors);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function fileUrl(path: string) {
  return /^https?:\/\//.test(path) ? path : `${API_URL}${path}`;
}

export const api = {
  health: (signal?: AbortSignal) => request<Health>("/api/health", { signal }),
  createScan: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<Scan>("/api/scans", { method: "POST", body });
  },
  getScan: (id: string, signal?: AbortSignal) => request<Scan>(`/api/scans/${encodeURIComponent(id)}`, { signal }),
  createReceipt: (input: ReceiptInput) =>
    request<Receipt>("/api/receipts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    }).then((receipt) => {
      bumpReceipts();
      return receipt;
    }),
  listReceipts: (signal?: AbortSignal) => request<Receipt[]>("/api/receipts", { signal }),
  deleteReceipt: (id: number) => request<void>(`/api/receipts/${id}`, { method: "DELETE" }).then(bumpReceipts),
  stats: (query: { from?: string; to?: string; currency?: string }, signal?: AbortSignal) => {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) if (value) params.set(key, value);
    const suffix = params.size ? `?${params}` : "";
    return request<Stats>(`/api/stats${suffix}`, { signal });
  },
};
