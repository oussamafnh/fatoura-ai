"use client";

import { useState } from "react";
import { formatCompact, formatMoney, formatMonth } from "@/lib/format";

type Point = { month: string; total: number };

function fillMonths(data: Point[]) {
  if (!data.length) return [];
  const sorted = [...data].sort((a, b) => a.month.localeCompare(b.month));
  const totals = new Map(sorted.map((p) => [p.month, p.total]));
  const [endYear, endMonth] = sorted[sorted.length - 1].month.split("-").map(Number);
  let [year, month] = sorted[0].month.split("-").map(Number);
  const filled: Point[] = [];
  while (year < endYear || (year === endYear && month <= endMonth)) {
    const key = `${year}-${String(month).padStart(2, "0")}`;
    filled.push({ month: key, total: totals.get(key) ?? 0 });
    month += 1;
    if (month > 12) {
      month = 1;
      year += 1;
    }
  }
  return filled.slice(-24);
}

function scaleFor(max: number) {
  const rough = (max || 1) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough) ?? 10 * power;
  const top = step * Math.max(1, Math.ceil((max || 1) / step));
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step);
  return { top, ticks };
}

export function MonthChart({ data, currency }: { data: Point[]; currency: string }) {
  const [active, setActive] = useState<string | null>(null);
  const months = fillMonths(data);
  if (!months.length) return <p className="py-16 text-center text-sm text-muted">Nothing spent in this range.</p>;
  const { top, ticks } = scaleFor(Math.max(...months.map((p) => p.total)));
  const every = Math.ceil(months.length / 8);

  return (
    <figure className="pt-6">
      <figcaption className="sr-only">Total spent per month in {currency}</figcaption>
      <div className="flex gap-3">
        <div aria-hidden="true" className="relative h-56 w-10 text-right text-[11px] text-muted tabular-nums">
          {ticks.map((tick) => (
            <span key={tick} className="absolute right-0 translate-y-1/2" style={{ bottom: `${(tick / top) * 100}%` }}>
              {formatCompact(tick)}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div className="relative h-56">
            {ticks.map((tick) => (
              <span
                key={tick}
                aria-hidden="true"
                className="absolute inset-x-0 border-t border-line"
                style={{ bottom: `${(tick / top) * 100}%` }}
              />
            ))}
            <div className="absolute inset-0 flex">
              {months.map((point, index) => {
                const height = (point.total / top) * 100;
                const shown = active === point.month;
                const align =
                  index < months.length / 4 ? "left-0" : index > (months.length * 3) / 4 ? "right-0" : "left-1/2 -translate-x-1/2";
                return (
                  <button
                    key={point.month}
                    type="button"
                    aria-label={`${formatMonth(point.month, true)}: ${formatMoney(point.total, currency)}`}
                    onPointerEnter={() => setActive(point.month)}
                    onPointerLeave={() => setActive(null)}
                    onFocus={() => setActive(point.month)}
                    onBlur={() => setActive(null)}
                    className="relative flex h-full min-w-0 flex-1 cursor-default items-end justify-center rounded-md px-[2px]"
                  >
                    <span
                      style={{ height: `${height}%` }}
                      className={`w-full max-w-10 rounded-t-[2px] bg-fg ${active && !shown ? "opacity-30" : "opacity-80"}`}
                    />
                    {months.length <= 8 && point.total > 0 && !shown && (
                      <span
                        aria-hidden="true"
                        className="pointer-events-none absolute text-[11px] text-muted tabular-nums"
                        style={{ bottom: `calc(${height}% + 4px)` }}
                      >
                        {formatCompact(point.total)}
                      </span>
                    )}
                    {shown && (
                      <span
                        aria-hidden="true"
                        className={`pointer-events-none absolute z-10 rounded-md border border-line bg-surface px-3 py-2 text-left text-xs whitespace-nowrap ${align}`}
                        style={{ bottom: `calc(${height}% + 8px)` }}
                      >
                        <span className="block text-muted">{formatMonth(point.month, true)}</span>
                        <span className="block font-medium tabular-nums">{formatMoney(point.total, currency)}</span>
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
          <div aria-hidden="true" className="mt-2 flex text-[11px] text-muted">
            {months.map((point, index) => (
              <span key={point.month} className="flex min-w-0 flex-1 justify-center whitespace-nowrap">
                {(months.length - 1 - index) % every === 0 ? formatMonth(point.month) : ""}
              </span>
            ))}
          </div>
        </div>
      </div>
    </figure>
  );
}
