"use client";

import { useState } from "react";
import { CloseIcon, ReceiptIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { fileUrl, type Receipt } from "@/lib/api";
import { cx } from "@/lib/cx";
import { formatDate, formatMoney } from "@/lib/format";

function extras(receipt: Receipt) {
  const d = receipt.details;
  if (!d) return [];
  const money = (value: number | null) => (value === null ? null : formatMoney(value, receipt.currency));
  const rows: { label: string; value: string | null }[] = [
    { label: "HT", value: money(d.ht) },
    { label: "TVA", value: money(d.tva) },
    { label: "TVA rate", value: d.tvaRate === null ? null : `${d.tvaRate} %` },
    { label: "TTC", value: money(d.ttc) },
    { label: "ICE", value: d.ice },
    { label: "Invoice no.", value: d.invoiceNo },
    { label: "Phone", value: d.phone },
  ];
  return rows.filter((row): row is { label: string; value: string } => row.value !== null);
}

function Content({ receipt, onClose }: { receipt: Receipt; onClose: () => void }) {
  const [failed, setFailed] = useState(false);
  const summary = [
    { label: "Vendor", value: receipt.vendor },
    { label: "Date", value: formatDate(receipt.date) },
    { label: "Total", value: formatMoney(receipt.total, receipt.currency) },
  ];

  const more = extras(receipt);
  const items = receipt.details?.items ?? [];
  const hasMore = more.length > 0 || items.length > 0;
  const amount = (value: number | null) => (value === null ? "" : formatMoney(value, receipt.currency));

  return (
    <div className="flex w-[min(34rem,calc(100vw-2.5rem))] flex-col gap-3 p-3">
      <div className="flex justify-center overflow-hidden rounded-md bg-bg">
        {receipt.imageUrl && !failed ? (
          <img
            src={fileUrl(receipt.imageUrl)}
            alt={`Receipt from ${receipt.vendor}`}
            onError={() => setFailed(true)}
            className={cx("w-full object-contain", hasMore ? "h-[max(10rem,calc(100dvh-26rem))]" : "h-[max(12rem,calc(100dvh-14rem))]")}
          />
        ) : (
          <div className="flex h-64 flex-col items-center justify-center gap-3 text-sm text-muted">
            <ReceiptIcon className="size-8" />
            {receipt.imageUrl ? "The image could not be loaded." : "No image for this receipt."}
          </div>
        )}
      </div>
      <dl className="grid grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1.1fr)] gap-3 rounded-md border border-line px-3 py-2.5">
        {summary.map((item) => (
          <div key={item.label} className="min-w-0">
            <dt className="text-[11px] text-muted">{item.label}</dt>
            <dd dir="auto" title={item.value} className="truncate text-sm font-medium tabular-nums">
              {item.value}
            </dd>
          </div>
        ))}
      </dl>
      {hasMore && (
        <div className="max-h-48 space-y-3 overflow-y-auto rounded-md border border-line px-3 py-2.5">
          {more.length > 0 && (
            <dl className="grid grid-cols-2 gap-x-3 gap-y-2 sm:grid-cols-3">
              {more.map((item) => (
                <div key={item.label} className="min-w-0">
                  <dt className="text-[11px] text-muted">{item.label}</dt>
                  <dd dir="auto" title={item.value} className="truncate text-sm tabular-nums">
                    {item.value}
                  </dd>
                </div>
              ))}
            </dl>
          )}
          {items.length > 0 && (
            <table className="w-full text-xs">
              <caption className="sr-only">Line items</caption>
              <thead>
                <tr className="text-left text-muted">
                  <th scope="col" className="py-1 pr-2 font-normal">
                    Item
                  </th>
                  <th scope="col" className="px-2 py-1 text-right font-normal">
                    Qty
                  </th>
                  <th scope="col" className="px-2 py-1 text-right font-normal">
                    Unit price
                  </th>
                  <th scope="col" className="py-1 pl-2 text-right font-normal">
                    Amount
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((item, index) => (
                  <tr key={index} className="border-t border-line">
                    <td dir="auto" className="max-w-0 truncate py-1.5 pr-2" title={item.description ?? ""}>
                      {item.description}
                    </td>
                    <td className="px-2 py-1.5 text-right whitespace-nowrap tabular-nums">{item.qty ?? ""}</td>
                    <td className="px-2 py-1.5 text-right whitespace-nowrap tabular-nums">{amount(item.unitPrice)}</td>
                    <td className="py-1.5 pl-2 text-right whitespace-nowrap tabular-nums">{amount(item.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
      <div className="flex justify-end">
        <Button onClick={onClose} autoFocus>
          <CloseIcon />
          Close
        </Button>
      </div>
    </div>
  );
}

export function ReceiptDialog({ receipt, onClose }: { receipt: Receipt | null; onClose: () => void }) {
  return (
    <Modal open={receipt !== null} onClose={onClose} label="Receipt details">
      {receipt && <Content key={receipt.id} receipt={receipt} onClose={onClose} />}
    </Modal>
  );
}
