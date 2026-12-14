"use client";

import { useCallback, useId, useRef, useState } from "react";
import { CalendarIcon } from "@/components/icons";
import { cx } from "@/lib/cx";
import { guessIso, parseIso } from "@/lib/dates";
import { formatDate } from "@/lib/format";
import { Calendar } from "./calendar";
import { Popover } from "./popover";

function usePicker() {
  const id = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  const done = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  return { id, trigger, open, setOpen, close, done };
}

type PickerProps = {
  value: string;
  labelledBy: string;
  onChange: (value: string) => void;
  min?: string;
  max?: string;
  range?: { from: string; to: string };
};

export function DatePicker({ value, labelledBy, onChange, min, max, range }: PickerProps) {
  const { id, trigger, open, setOpen, close, done } = usePicker();
  const pick = (next: string) => {
    onChange(next);
    done();
  };

  return (
    <>
      <button
        ref={trigger}
        id={`${id}-trigger`}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-labelledby={`${labelledBy} ${id}-trigger`}
        onClick={() => setOpen(!open)}
        className="flex h-9 w-36 items-center justify-between gap-2 rounded-md border border-line bg-bg px-3 text-sm tabular-nums hover:border-line-strong"
      >
        <span className={cx(!value && "text-muted")}>{value ? formatDate(value) : "Any date"}</span>
        <CalendarIcon className="size-4 text-muted" />
      </button>
      <Popover open={open} anchor={trigger} onClose={close} role="dialog" label="Choose a date">
        <Calendar value={value} min={min} max={max} range={range} onSelect={pick} onClear={() => pick("")} />
      </Popover>
    </>
  );
}

type InputProps = Omit<React.InputHTMLAttributes<HTMLInputElement>, "value" | "onChange" | "type"> & {
  value: string;
  onChange: (value: string) => void;
};

export function DateInput({ value, onChange, className, ...props }: InputProps) {
  const { trigger, open, setOpen, close, done } = usePicker();
  const pick = (next: string) => {
    onChange(next);
    done();
  };

  return (
    <div className="relative">
      <input type="text" value={value} onChange={(event) => onChange(event.target.value)} className={cx("field !pr-12", className)} {...props} />
      <button
        ref={trigger}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label="Open calendar"
        onClick={() => setOpen(!open)}
        className="absolute top-0.5 right-0.5 grid size-8 place-items-center rounded-md text-muted hover:bg-raised hover:text-fg"
      >
        <CalendarIcon />
      </button>
      <Popover open={open} anchor={trigger} onClose={close} role="dialog" label="Choose a date">
        <Calendar
          value={parseIso(value) ? value : ""}
          start={guessIso(value) ?? undefined}
          clearable={value !== ""}
          onSelect={pick}
          onClear={() => pick("")}
        />
      </Popover>
    </div>
  );
}
