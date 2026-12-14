"use client";

import { formatAmount, formatMoney } from "@/lib/format";

export function TopVendors({ data, currency }: { data: { vendor: string; total: number }[]; currency: string }) {
  if (!data.length) return <p className="py-8 text-center text-sm text-muted">No vendors in this view.</p>;
  const max = Math.max(...data.map((v) => v.total), 1);

  return (
    <ol className="space-y-3">
      {data.map((item) => (
        <li key={item.vendor} title={`${item.vendor}: ${formatMoney(item.total, currency)}`} className="group">
          <div className="mb-1.5 flex justify-between gap-3 text-sm">
            <span className="truncate">{item.vendor}</span>
            <span className="text-muted tabular-nums group-hover:text-fg">{formatAmount(item.total)}</span>
          </div>
          <div aria-hidden="true" className="h-1.5 rounded-[2px] bg-raised">
            <div style={{ width: `${(item.total / max) * 100}%` }} className="h-full rounded-[2px] bg-fg opacity-80 group-hover:opacity-100" />
          </div>
        </li>
      ))}
    </ol>
  );
}
