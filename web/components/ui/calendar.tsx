"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronLeftIcon, ChevronRightIcon } from "@/components/icons";
import { cx } from "@/lib/cx";
import { addDays, addMonths, monthGrid, parseIso, todayIso, weekday } from "@/lib/dates";

type Props = {
  value: string;
  start?: string;
  min?: string;
  max?: string;
  clearable?: boolean;
  range?: { from: string; to: string };
  onSelect: (value: string) => void;
  onClear: () => void;
};

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MONTH_NAMES = Array.from({ length: 12 }, (_, i) =>
  new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: "UTC" }).format(Date.UTC(2024, i, 1)),
);
const heading = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });
const full = new Intl.DateTimeFormat("en-GB", { dateStyle: "full", timeZone: "UTC" });

const arrow = "grid size-8 place-items-center rounded-md text-muted hover:bg-raised hover:text-fg";

export function Calendar({ value, start, min, max, clearable = Boolean(value), range, onSelect, onClear }: Props) {
  const root = useRef<HTMLDivElement>(null);
  const moveFocus = useRef(true);
  const [view, setView] = useState<"days" | "months">("days");
  const [hover, setHover] = useState("");
  const [focused, setFocused] = useState(() => {
    const first = [value, start, range?.from, range?.to].find((date) => date && parseIso(date)) || todayIso();
    if (min && first < min) return min;
    if (max && first > max) return max;
    return first;
  });

  const today = todayIso();
  const year = Number(focused.slice(0, 4));
  const month = Number(focused.slice(5, 7)) - 1;
  const title = heading.format(Date.UTC(year, month, 1));
  const step = view === "days" ? 1 : 12;
  const unit = view === "days" ? "month" : "year";
  const blocked = (date: string) => Boolean((min && date < min) || (max && date > max));
  const low = range ? range.from || (range.to && hover) || "" : "";
  const high = range ? range.to || (range.from && hover) || "" : "";

  useEffect(() => {
    if (!moveFocus.current) return;
    moveFocus.current = false;
    root.current?.querySelector<HTMLButtonElement>('[data-focus="true"]')?.focus({ preventScroll: true });
  }, [focused, view]);

  function go(next: string) {
    moveFocus.current = true;
    setFocused(next);
  }

  function onDaysKey(event: React.KeyboardEvent) {
    const jump = event.shiftKey ? 12 : 1;
    const moves: Record<string, () => string> = {
      ArrowLeft: () => addDays(focused, -1),
      ArrowRight: () => addDays(focused, 1),
      ArrowUp: () => addDays(focused, -7),
      ArrowDown: () => addDays(focused, 7),
      Home: () => addDays(focused, -weekday(focused)),
      End: () => addDays(focused, 6 - weekday(focused)),
      PageUp: () => addMonths(focused, -jump),
      PageDown: () => addMonths(focused, jump),
    };
    if (!(event.key in moves)) return;
    event.preventDefault();
    go(moves[event.key]());
  }

  function onMonthsKey(event: React.KeyboardEvent) {
    const moves: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -3, ArrowDown: 3, PageUp: -12, PageDown: 12 };
    if (!(event.key in moves)) return;
    event.preventDefault();
    go(addMonths(focused, moves[event.key]));
  }

  function trap(event: React.KeyboardEvent) {
    if (event.key !== "Tab") return;
    const items = [...(root.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled):not([tabindex='-1'])") ?? [])];
    const edge = event.shiftKey ? items[0] : items.at(-1);
    if (document.activeElement !== edge) return;
    event.preventDefault();
    (event.shiftKey ? items.at(-1) : items[0])?.focus();
  }

  return (
    <div ref={root} onKeyDown={trap} className="w-[17.5rem] p-3">
      <div className="mb-2 flex items-center justify-between">
        <button type="button" className={arrow} aria-label={`Previous ${unit}`} onClick={() => setFocused(addMonths(focused, -step))}>
          <ChevronLeftIcon />
        </button>
        <button
          type="button"
          aria-label={view === "days" ? `${title}, choose month and year` : `${year}, back to days`}
          onClick={() => {
            moveFocus.current = true;
            setView(view === "days" ? "months" : "days");
          }}
          className="rounded-md px-3 py-1 text-sm font-semibold hover:bg-raised"
        >
          {view === "days" ? title : year}
        </button>
        <button type="button" className={arrow} aria-label={`Next ${unit}`} onClick={() => setFocused(addMonths(focused, step))}>
          <ChevronRightIcon />
        </button>
      </div>
      <p className="sr-only" aria-live="polite">
        {title}
      </p>

      {view === "days" ? (
        <div
          key={focused.slice(0, 7)}
          role="grid"
          aria-label={title}
          onKeyDown={onDaysKey}
          onPointerLeave={() => setHover("")}
        >
          <div role="row" className="grid grid-cols-7">
            {WEEKDAYS.map((day) => (
              <span key={day} role="columnheader" aria-label={day} className="py-1 text-center text-[11px] text-muted">
                {day.slice(0, 2)}
              </span>
            ))}
          </div>
          {monthGrid(focused).map((week) => (
            <div key={week[0]} role="row" className="grid grid-cols-7">
              {week.map((date) => {
                const selected = date === value || (range !== undefined && (date === range.from || date === range.to));
                const between = low !== "" && high !== "" && low < high && date >= low && date <= high;
                const outside = date.slice(0, 7) !== focused.slice(0, 7);
                return (
                  <div
                    key={date}
                    role="gridcell"
                    aria-selected={selected}
                    className={cx(
                      "py-0.5",
                      between && "bg-raised",
                      between && date === low && "rounded-l-md",
                      between && date === high && "rounded-r-md",
                    )}
                  >
                    <button
                      type="button"
                      data-focus={date === focused}
                      tabIndex={date === focused ? 0 : -1}
                      disabled={blocked(date)}
                      aria-label={full.format(parseIso(date) ?? 0)}
                      aria-current={date === today ? "date" : undefined}
                      onPointerEnter={() => setHover(date)}
                      onClick={() => onSelect(date)}
                      className={cx(
                        "mx-auto grid size-8 place-items-center rounded-md text-xs tabular-nums disabled:opacity-25",
                        selected ? "bg-primary font-semibold text-primary-fg" : "enabled:hover:bg-raised",
                        !selected && outside && "text-muted opacity-60",
                        !selected && date === today && "border border-line-strong font-semibold",
                      )}
                    >
                      {Number(date.slice(8))}
                    </button>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      ) : (
        <div role="group" aria-label={`Months of ${year}`} onKeyDown={onMonthsKey} className="grid grid-cols-3 gap-2 py-2">
          {MONTH_NAMES.map((name, index) => (
            <button
              key={name}
              type="button"
              data-focus={index === month}
              aria-pressed={index === month}
              onClick={() => {
                moveFocus.current = true;
                setFocused(addMonths(focused, index - month));
                setView("days");
              }}
              className={cx("h-12 rounded-md text-sm", index === month ? "bg-primary font-semibold text-primary-fg" : "hover:bg-raised")}
            >
              {name}
            </button>
          ))}
        </div>
      )}

      <div className="mt-2 flex justify-between border-t border-line pt-2">
        <button
          type="button"
          onClick={onClear}
          disabled={!clearable}
          className="rounded-md px-3 py-1 text-xs text-muted hover:text-fg disabled:opacity-40"
        >
          Clear
        </button>
        <button
          type="button"
          onClick={() => onSelect(today)}
          disabled={blocked(today)}
          className="rounded-md border border-line px-3 py-1 text-xs font-medium hover:bg-raised disabled:opacity-40"
        >
          Today
        </button>
      </div>
    </div>
  );
}
