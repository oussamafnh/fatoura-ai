"use client";

import { useState } from "react";
import { CloseIcon, ReceiptIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { fileUrl, type Receipt } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";

function Content({ receipt, onClose }: { receipt: Receipt; onClose: () => void }) {
  const [failed, setFailed] = useState(false);
  const details = [
    { label: "Vendor", value: receipt.vendor },
    { label: "Date", value: formatDate(receipt.date) },
    { label: "Total", value: formatMoney(receipt.total, receipt.currency) },
  ];

  return (
    <div className="flex w-[min(34rem,calc(100vw-2.5rem))] flex-col gap-3 p-3">
      <div className="flex justify-center overflow-hidden rounded-md bg-bg">
        {receipt.imageUrl && !failed ? (
          <img
            src={fileUrl(receipt.imageUrl)}
            alt={`Receipt from ${receipt.vendor}`}
            onError={() => setFailed(true)}
            className="h-[max(12rem,calc(100dvh-14rem))] w-full object-contain"
          />
        ) : (
          <div className="flex h-64 flex-col items-center justify-center gap-3 text-sm text-muted">
            <ReceiptIcon className="size-8" />
            {receipt.imageUrl ? "The image could not be loaded." : "No image for this receipt."}
          </div>
        )}
      </div>
      <dl className="grid grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1.1fr)] gap-3 rounded-md border border-line px-3 py-2.5">
        {details.map((item) => (
          <div key={item.label} className="min-w-0">
            <dt className="text-[11px] text-muted">{item.label}</dt>
            <dd dir="auto" title={item.value} className="truncate text-sm font-medium tabular-nums">
              {item.value}
            </dd>
          </div>
        ))}
      </dl>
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
