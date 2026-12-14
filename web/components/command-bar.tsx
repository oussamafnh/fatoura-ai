"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { cx } from "@/lib/cx";
import { SearchIcon } from "./icons";
import { useScan } from "./scan/scan-provider";
import { toggleTheme } from "./theme";
import { Modal } from "./ui/modal";

export function CommandBar() {
  const router = useRouter();
  const { phase, reset } = useScan();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(0);

  const commands = [
    { label: "Go to Overview", run: () => router.push("/") },
    { label: "Go to Scan", run: () => router.push("/scan") },
    { label: "Go to Receipts", run: () => router.push("/receipts") },
    {
      label: "Scan a new receipt",
      run: () => {
        if (phase === "saved" || phase === "failed") reset();
        router.push("/scan");
      },
    },
    { label: "Toggle light / dark theme", run: toggleTheme },
  ];
  const matches = commands.filter((c) => c.label.toLowerCase().includes(query.trim().toLowerCase()));
  const active = Math.min(selected, Math.max(matches.length - 1, 0));

  function close() {
    setOpen(false);
    setQuery("");
    setSelected(0);
  }

  function run(index: number) {
    const command = matches[index];
    if (!command) return;
    close();
    command.run();
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((value) => !value);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setSelected((active + step + matches.length) % Math.max(matches.length, 1));
    }
    if (event.key === "Enter") {
      event.preventDefault();
      run(active);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="ml-auto flex h-8 shrink-0 items-center gap-2 rounded-md border border-line px-2.5 text-sm text-muted hover:bg-raised hover:text-fg md:w-60"
      >
        <SearchIcon />
        <span className="sr-only md:not-sr-only">Jump to…</span>
        <kbd className="ml-auto hidden rounded-md border border-line px-1.5 font-mono text-[11px] md:block">Ctrl K</kbd>
      </button>
      <Modal open={open} onClose={close} label="Command menu" className="mt-[12vh] w-[min(32rem,92vw)]">
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls="command-list"
          aria-activedescendant={matches[active] ? `command-${active}` : undefined}
          aria-label="Search commands"
          placeholder="Type a command…"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setSelected(0);
          }}
          onKeyDown={onKeyDown}
          className="w-full border-b border-line bg-transparent px-4 py-3.5 text-sm outline-none"
        />
        <ul id="command-list" role="listbox" aria-label="Commands" className="max-h-72 overflow-auto p-2">
          {matches.map((command, index) => (
            <li
              key={command.label}
              id={`command-${index}`}
              role="option"
              aria-selected={index === active}
              onPointerMove={() => setSelected(index)}
              onClick={() => run(index)}
              className={cx("cursor-pointer rounded-md px-3 py-2 text-sm", index === active ? "bg-raised" : "text-muted")}
            >
              {command.label}
            </li>
          ))}
          {!matches.length && <li className="px-3 py-6 text-center text-sm text-muted">No matching command</li>}
        </ul>
      </Modal>
    </>
  );
}
