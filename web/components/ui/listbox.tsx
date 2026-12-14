"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { CheckIcon, ChevronDownIcon } from "@/components/icons";
import { cx } from "@/lib/cx";
import { Popover } from "./popover";

type Props = {
  value: string;
  options: readonly string[];
  onChange: (value: string) => void;
  labelledBy: string;
  invalid?: boolean;
  describedBy?: string;
  className?: string;
};

export function Listbox({ value, options, onChange, labelledBy, invalid, describedBy, className }: Props) {
  const id = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const typed = useRef({ text: "", at: 0 });
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    if (open) list.current?.focus({ preventScroll: true });
  }, [open]);

  function show() {
    setActive(Math.max(options.indexOf(value), 0));
    setOpen(true);
  }

  function choose(index: number) {
    onChange(options[index]);
    setOpen(false);
    trigger.current?.focus();
  }

  function onKeyDown(event: React.KeyboardEvent) {
    const last = options.length - 1;
    const moves: Record<string, number> = {
      ArrowDown: Math.min(active + 1, last),
      ArrowUp: Math.max(active - 1, 0),
      Home: 0,
      End: last,
    };
    if (event.key in moves) {
      event.preventDefault();
      setActive(moves[event.key]);
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      choose(active);
    } else if (event.key === "Tab") {
      trigger.current?.focus();
      setOpen(false);
    } else if (event.key.length === 1) {
      const now = event.timeStamp;
      const text = (now - typed.current.at < 600 ? typed.current.text : "") + event.key.toLowerCase();
      typed.current = { text, at: now };
      const match = options.findIndex((option) => option.toLowerCase().startsWith(text));
      if (match !== -1) setActive(match);
    }
  }

  return (
    <>
      <button
        ref={trigger}
        id={`${id}-trigger`}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? `${id}-list` : undefined}
        aria-labelledby={`${labelledBy} ${id}-trigger`}
        aria-describedby={describedBy}
        onClick={() => (open ? close() : show())}
        onKeyDown={(event) => {
          if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
          event.preventDefault();
          show();
        }}
        className={cx(
          "flex h-9 items-center justify-between gap-2 rounded-md border bg-bg px-3 text-sm text-fg",
          invalid ? "border-danger" : "border-line hover:border-line-strong",
          className,
        )}
      >
        {value}
        <ChevronDownIcon className={cx("size-3.5 text-muted", open && "rotate-180")} />
      </button>
      <Popover open={open} anchor={trigger} onClose={close} matchWidth>
        <ul
          ref={list}
          id={`${id}-list`}
          role="listbox"
          tabIndex={-1}
          aria-labelledby={labelledBy}
          aria-activedescendant={`${id}-${active}`}
          onKeyDown={onKeyDown}
          className="p-1 outline-none"
        >
          {options.map((option, index) => (
            <li
              key={option}
              id={`${id}-${index}`}
              role="option"
              aria-selected={option === value}
              onPointerMove={() => setActive(index)}
              onClick={() => choose(index)}
              className={cx(
                "flex cursor-pointer items-center justify-between gap-4 rounded-md px-2 py-1.5 text-sm",
                index === active && "bg-raised",
              )}
            >
              {option}
              <CheckIcon className={cx("size-3.5", option !== value && "invisible")} />
            </li>
          ))}
        </ul>
      </Popover>
    </>
  );
}
