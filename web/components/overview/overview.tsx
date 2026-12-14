"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { ReceiptIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/date-picker";
import { Listbox } from "@/components/ui/listbox";
import { Card, CardTitle } from "@/components/ui/card";
import { CountUp } from "@/components/ui/count-up";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { api, fileUrl, type Receipt, type Stats } from "@/lib/api";
import { formatAmount, formatDate, formatMoney } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import { MonthChart } from "./month-chart";
import { ReceiptDialog } from "./receipt-dialog";
import { TopVendors } from "./top-vendors";

type Filters = { from: string; to: string; currency: string | null };

async function loadStats(filters: Filters, signal: AbortSignal) {
  const query = { from: filters.from, to: filters.to };
  const stats = await api.stats({ ...query, currency: filters.currency ?? undefined }, signal);
  if (!filters.currency && stats.currencies.length && !stats.currencies.includes(stats.currency))
    return api.stats({ ...query, currency: stats.currencies[0] }, signal);
  return stats;
}

function Kpi({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <Card>
      <h2 className="text-xs text-muted">{label}</h2>
      <p className="mt-2 truncate text-[26px] font-semibold tracking-tight tabular-nums">{children}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  );
}

const count = (value: number) => String(Math.round(value));
const percent = (value: number) => `${Math.round(value * 100)}%`;

function Kpis({ stats }: { stats: Stats }) {
  const money = useCallback((value: number) => formatAmount(value), []);
  const shares = [stats.untouched.vendor, stats.untouched.date, stats.untouched.total];
  const known = shares.filter((value): value is number => value !== null);
  const kept = known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
  const detail = ["vendor", "date", "total"]
    .map((name, i) => `${name} ${shares[i] === null ? "–" : percent(shares[i])}`)
    .join(" · ");

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Kpi label="Total spent" hint={stats.currency}>
        <CountUp value={stats.total} format={money} />
      </Kpi>
      <Kpi label="Receipts" hint="Saved in this view">
        <CountUp value={stats.count} format={count} />
      </Kpi>
      <Kpi label="Average receipt" hint={stats.currency}>
        <CountUp value={stats.count ? stats.total / stats.count : 0} format={money} />
      </Kpi>
      <Kpi label="Machine values kept" hint={detail}>
        {kept === null ? "–" : <CountUp value={kept} format={percent} />}
      </Kpi>
    </div>
  );
}

function Thumbnail({ receipt }: { receipt: Receipt }) {
  const [failed, setFailed] = useState(false);
  if (!receipt.imageUrl || failed)
    return (
      <span className="grid size-9 shrink-0 place-items-center rounded-md border border-line">
        <ReceiptIcon />
      </span>
    );
  return (
    <img
      src={fileUrl(receipt.imageUrl)}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
      className="size-9 shrink-0 rounded-md border border-line object-cover"
    />
  );
}

function Recent({ receipts, onOpen }: { receipts: Receipt[]; onOpen: (receipt: Receipt) => void }) {
  if (!receipts.length) return <p className="py-8 text-center text-sm text-muted">No receipts in this view.</p>;
  return (
    <ul className="divide-y divide-line">
      {receipts.map((receipt) => (
        <li key={receipt.id} className="py-0.5">
          <button
            type="button"
            aria-haspopup="dialog"
            onClick={() => onOpen(receipt)}
            className="-mx-2 flex w-[calc(100%+1rem)] items-center gap-3 rounded-md px-2 py-2 text-left hover:bg-raised"
          >
            <Thumbnail receipt={receipt} />
            <span className="min-w-0 flex-1">
              <span dir="auto" className="block truncate text-sm">
                {receipt.vendor}
              </span>
              <span className="block text-xs text-muted">{formatDate(receipt.date)}</span>
            </span>
            <span className="text-sm tabular-nums">{formatMoney(receipt.total, receipt.currency)}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

export function Overview() {
  const router = useRouter();
  const [opened, setOpened] = useState<Receipt | null>(null);
  const [filters, setFilters] = useState<Filters>({ from: "", to: "", currency: null });
  const stats = useResource(`stats|${filters.from}|${filters.to}|${filters.currency}`, (signal) =>
    loadStats(filters, signal),
  );
  const receipts = useResource("receipts", api.listReceipts);
  const data = stats.data;
  const filtered = Boolean(filters.from || filters.to);
  const currency = filters.currency ?? data?.currency ?? "MAD";
  const options = [...new Set([...(data?.currencies ?? []), currency])];
  const recent = (receipts.data ?? [])
    .filter(
      (r) =>
        r.currency === data?.currency &&
        (!filters.from || r.date >= filters.from) &&
        (!filters.to || r.date <= filters.to),
    )
    .slice(0, 5);
  const error = stats.error ?? receipts.error;
  const empty = data && !filtered && data.count === 0 && data.currencies.length === 0;

  return (
    <>
      <PageHeader title="Overview" description="Spending from the receipts you have reviewed and saved.">
        <div className="flex flex-wrap items-end gap-3">
          {(["from", "to"] as const).map((key) => (
            <div key={key} className="text-xs text-muted">
              <span id={`filter-${key}`} className="mb-1 block">
                {key === "from" ? "From" : "To"}
              </span>
              <div className="text-fg">
                <DatePicker
                  labelledBy={`filter-${key}`}
                  value={filters[key]}
                  min={key === "to" ? filters.from || undefined : undefined}
                  max={key === "from" ? filters.to || undefined : undefined}
                  range={{ from: filters.from, to: filters.to }}
                  onChange={(value) => setFilters((f) => ({ ...f, [key]: value }))}
                />
              </div>
            </div>
          ))}
          <div className="text-xs text-muted">
            <span id="filter-currency" className="mb-1 block">
              Currency
            </span>
            <Listbox
              labelledBy="filter-currency"
              value={currency}
              options={options}
              onChange={(value) => setFilters((f) => ({ ...f, currency: value }))}
              className="w-28"
            />
          </div>
          {filtered && (
            <Button variant="ghost" onClick={() => setFilters((f) => ({ ...f, from: "", to: "" }))}>
              Clear dates
            </Button>
          )}
        </div>
      </PageHeader>

      {error ? (
        <ErrorState
          error={error}
          onRetry={() => {
            stats.reload();
            receipts.reload();
          }}
        />
      ) : !data ? (
        <div role="status" aria-label="Loading overview" className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
          <Skeleton className="h-80" />
        </div>
      ) : empty ? (
        <EmptyState
          icon={<ReceiptIcon className="size-5" />}
          title="No receipts yet"
          description="Scan your first receipt. After you review and save it, your spending shows up here."
        >
          <Button variant="primary" onClick={() => router.push("/scan")}>Scan a receipt</Button>
        </EmptyState>
      ) : (
        <div aria-busy={stats.loading} className={`space-y-4 ${stats.loading ? "opacity-60" : ""}`}>
          <Kpis stats={data} />
          <Card>
            <CardTitle aside={data.currency}>Spending per month</CardTitle>
            <MonthChart data={data.perMonth} currency={data.currency} />
          </Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardTitle aside={data.currency}>Top vendors</CardTitle>
              <TopVendors data={data.topVendors} currency={data.currency} />
            </Card>
            <Card>
              <CardTitle
                aside={
                  <Link href="/receipts" className="rounded-md underline-offset-4 hover:text-fg hover:underline">
                    View all
                  </Link>
                }
              >
                Recent receipts
              </CardTitle>
              {receipts.data ? <Recent receipts={recent} onOpen={setOpened} /> : <Skeleton className="h-40" />}
            </Card>
          </div>
        </div>
      )}
      <ReceiptDialog receipt={opened} onClose={() => setOpened(null)} />
    </>
  );
}
