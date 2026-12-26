import type { Receipt } from "./api";
import { fileUrl } from "./api";

const formulaStart = /^\s*[=+\-@＝＋－＠]|^[\t\r\n]/;

function cell(value: string | number) {
  if (typeof value === "number") return String(value);
  const safe = formulaStart.test(value) ? `'${value}` : value;
  return `"${safe.replace(/"/g, '""')}"`;
}

export function downloadReceiptsCsv(receipts: Receipt[]) {
  const rows: (string | number)[][] = [
    [
      "id",
      "date",
      "vendor",
      "total",
      "currency",
      "ht",
      "tva",
      "tva_rate",
      "ttc",
      "ice",
      "invoice_no",
      "phone",
      "items_count",
      "fileName",
      "createdAt",
      "imageUrl",
    ],
    ...receipts.map((r) => [
      r.id,
      r.date,
      r.vendor,
      r.total,
      r.currency,
      r.details?.ht ?? "",
      r.details?.tva ?? "",
      r.details?.tvaRate ?? "",
      r.details?.ttc ?? "",
      r.details?.ice ?? "",
      r.details?.invoiceNo ?? "",
      r.details?.phone ?? "",
      r.details?.items.length ?? 0,
      r.fileName,
      r.createdAt,
      r.imageUrl ? fileUrl(r.imageUrl) : "",
    ]),
  ];
  const text = rows.map((row) => row.map(cell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿", text], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "fatoura-receipts.csv";
  link.click();
  URL.revokeObjectURL(url);
}
