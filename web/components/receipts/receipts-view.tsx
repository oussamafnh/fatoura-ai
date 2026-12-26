"use client";

import { AnimatePresence, motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { DownloadIcon, ReceiptIcon, SearchIcon, SortIcon, TrashIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { api, ApiError, fileUrl, type Receipt } from "@/lib/api";
import { downloadReceiptsCsv } from "@/lib/csv";
import { cx } from "@/lib/cx";
import { formatDate, formatMoney } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

type SortKey = "date" | "vendor" | "total" | "createdAt";
type Sort = { key: SortKey; ascending: boolean };

const COLUMNS: { key: SortKey; label: string; className?: string }[] = [
  { key: "vendor", label: "Vendor" },
  { key: "date", label: "Date", className: "hidden sm:table-cell" },
  { key: "createdAt", label: "Added", className: "hidden md:table-cell" },
  { key: "total", label: "Total", className: "text-right" },
];

function compare(a: Receipt, b: Receipt, key: SortKey) {
  if (key === "total") return a.total - b.total;
  return a[key].localeCompare(b[key]);
}

export function ReceiptsView() {
  const router = useRouter();
  const receipts = useResource("receipts", api.listReceipts);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>({ key: "createdAt", ascending: false });
  const [preview, setPreview] = useState<Receipt | null>(null);
  const [target, setTarget] = useState<Receipt | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [removed, setRemoved] = useState<number[]>([]);

  const all = (receipts.data ?? []).filter((r) => !removed.includes(r.id));
  const needle = query.trim().toLowerCase();
  const rows = all
    .filter((r) => `${r.vendor} ${r.date} ${r.total.toFixed(2)} ${r.currency} ${r.fileName} ${r.details?.invoiceNo ?? ""} ${r.details?.ice ?? ""} #${r.id}`.toLowerCase().includes(needle))
    .sort((a, b) => compare(a, b, sort.key) * (sort.ascending ? 1 : -1));
  const totals = rows.reduce<Record<string, number>>((sums, r) => ({ ...sums, [r.currency]: (sums[r.currency] ?? 0) + r.total }), {});

  function closeConfirm() {
    setTarget(null);
    setDeleteError("");
  }

  async function remove(receipt: Receipt) {
    setDeleting(true);
    setDeleteError("");
    try {
      await api.deleteReceipt(receipt.id);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) {
        setDeleteError(error instanceof Error ? error.message : "Delete failed.");
        setDeleting(false);
        return;
      }
    }
    setRemoved((ids) => [...ids, receipt.id]);
    setDeleting(false);
    setTarget(null);
    receipts.reload();
  }

  return (
    <>
      <PageHeader title="Receipts" description="Everything you have saved.">
        <Button onClick={() => downloadReceiptsCsv(rows)} disabled={!rows.length}>
          <DownloadIcon />
          Export CSV
        </Button>
      </PageHeader>

      {receipts.error ? (
        <ErrorState error={receipts.error} onRetry={receipts.reload} />
      ) : !receipts.data ? (
        <div role="status" aria-label="Loading receipts" className="space-y-2">
          {[0, 1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-14" />
          ))}
        </div>
      ) : !all.length ? (
        <EmptyState icon={<ReceiptIcon className="size-5" />} title="No receipts yet" description="Saved receipts are listed here.">
          <Button variant="primary" onClick={() => router.push("/scan")}>Scan a receipt</Button>
        </EmptyState>
      ) : (
        <>
          <div className="relative mb-3">
            <SearchIcon className="pointer-events-none absolute top-3 left-3 size-4 text-muted" />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              aria-label="Search receipts"
              placeholder="Search vendor, date, amount, file, invoice no…"
              className="field !pl-9"
            />
          </div>
          <div className="relative overflow-x-auto rounded-md border border-line bg-surface">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-left text-xs text-muted">
                  <th scope="col" className="hidden w-14 px-4 py-3 font-normal sm:table-cell">
                    <span className="sr-only">Preview</span>
                  </th>
                  {COLUMNS.map((column) => {
                    const active = sort.key === column.key;
                    return (
                      <th
                        key={column.key}
                        scope="col"
                        aria-sort={active ? (sort.ascending ? "ascending" : "descending") : "none"}
                        className={cx("px-3 py-3 font-normal", column.className)}
                      >
                        <button
                          type="button"
                          onClick={() => setSort({ key: column.key, ascending: active ? !sort.ascending : column.key === "vendor" })}
                          className={cx(
                            "inline-flex items-center gap-1 rounded-md hover:text-fg",
                            column.key === "total" && "flex-row-reverse",
                            active && "text-fg",
                          )}
                        >
                          {column.label}
                          <SortIcon className={cx("size-3 transition", !active && "opacity-0", active && sort.ascending && "rotate-180")} />
                        </button>
                      </th>
                    );
                  })}
                  <th scope="col" className="w-14 px-3 py-3 font-normal">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                <AnimatePresence>
                  {rows.map((receipt, index) => (
                    <motion.tr
                      key={receipt.id}
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      transition={{ delay: Math.min(index, 12) * 0.03 }}
                      className="border-b border-line transition-colors last:border-0 hover:bg-raised"
                    >
                      <td className="hidden px-4 py-2 sm:table-cell">
                        {receipt.imageUrl ? (
                          <button
                            type="button"
                            onClick={() => setPreview(receipt)}
                            aria-label={`Preview receipt from ${receipt.vendor}`}
                            className="block size-10 overflow-hidden rounded-md border border-line hover:border-fg"
                          >
                            <img src={fileUrl(receipt.imageUrl)} alt="" loading="lazy" className="size-full object-cover" />
                          </button>
                        ) : (
                          <span className="grid size-10 place-items-center rounded-md border border-line">
                            <ReceiptIcon />
                          </span>
                        )}
                      </td>
                      <td className="max-w-32 px-3 py-2 sm:max-w-56">
                        <span dir="auto" className="block truncate">
                          {receipt.vendor}
                        </span>
                        <span className="block truncate font-mono text-[11px] text-muted max-sm:hidden">{receipt.fileName}</span>
                        <span className="block text-[11px] text-muted tabular-nums sm:hidden">{formatDate(receipt.date)}</span>
                      </td>
                      <td className="hidden px-3 py-2 whitespace-nowrap tabular-nums sm:table-cell">{formatDate(receipt.date)}</td>
                      <td className="hidden px-3 py-2 whitespace-nowrap text-muted tabular-nums md:table-cell">
                        {formatDate(receipt.createdAt)}
                      </td>
                      <td className="px-3 py-2 text-right font-medium whitespace-nowrap tabular-nums">
                        {formatMoney(receipt.total, receipt.currency)}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => setTarget(receipt)}
                          aria-label={`Delete receipt from ${receipt.vendor}, ${formatMoney(receipt.total, receipt.currency)}`}
                          className="grid size-9 place-items-center rounded-md text-muted hover:bg-danger/10 hover:text-danger"
                        >
                          <TrashIcon />
                        </button>
                      </td>
                    </motion.tr>
                  ))}
                </AnimatePresence>
              </tbody>
            </table>
            {!rows.length && <p className="py-10 text-center text-sm text-muted">No receipt matches “{query}”.</p>}
          </div>
          <p role="status" className="mt-3 flex flex-wrap justify-between gap-2 text-xs text-muted tabular-nums">
            <span>
              {rows.length} of {all.length} receipts
            </span>
            <span>
              {Object.entries(totals)
                .map(([currency, total]) => formatMoney(total, currency))
                .join(" · ")}
            </span>
          </p>
        </>
      )}

      <Modal open={preview !== null} onClose={() => setPreview(null)} label="Receipt preview" className="max-w-[92vw]">
        {preview?.imageUrl && (
          <div className="p-3">
            <img src={fileUrl(preview.imageUrl)} alt={`Receipt from ${preview.vendor}`} className="max-h-[78vh] rounded-md" />
            <div className="mt-3 flex items-center justify-between gap-4">
              <p className="truncate text-sm">
                {preview.vendor} · {formatMoney(preview.total, preview.currency)}
              </p>
              <Button onClick={() => setPreview(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <Modal open={target !== null} onClose={closeConfirm} label="Confirm deletion" className="w-[min(26rem,92vw)]">
        {target && (
          <div className="p-5">
            <h2 className="font-medium">Delete this receipt?</h2>
            <p className="mt-2 text-sm text-muted">
              {target.vendor}, {formatDate(target.date)}, {formatMoney(target.total, target.currency)}. This cannot be undone.
            </p>
            {deleteError && (
              <p role="alert" className="mt-3 text-sm text-danger">
                {deleteError}
              </p>
            )}
            <div className="mt-6 flex justify-end gap-3">
              <Button variant="ghost" onClick={closeConfirm} autoFocus>
                Cancel
              </Button>
              <Button variant="danger" onClick={() => remove(target)} disabled={deleting}>
                {deleting ? "Deleting…" : "Delete receipt"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </>
  );
}
