"use client";

import { useEffect, useId, useRef, useState } from "react";
import { AlertIcon, ChevronDownIcon, CloseIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { cx } from "@/lib/cx";
import {
  detailErrorKey,
  hasItemValue,
  useScan,
  type DetailKey,
  type DraftItem,
  type ItemKey,
} from "./scan-provider";

const FIELDS: { key: DetailKey; label: string; inputMode: "text" | "decimal" | "numeric" | "tel"; placeholder: string }[] = [
  { key: "ht", label: "HT (before tax)", inputMode: "decimal", placeholder: "0.00" },
  { key: "tva", label: "TVA (tax amount)", inputMode: "decimal", placeholder: "0.00" },
  { key: "ttc", label: "TTC (with tax)", inputMode: "decimal", placeholder: "0.00" },
  { key: "tvaRate", label: "TVA rate (%)", inputMode: "decimal", placeholder: "20" },
  { key: "ice", label: "ICE", inputMode: "numeric", placeholder: "15 digits" },
  { key: "invoiceNo", label: "Invoice no.", inputMode: "text", placeholder: "Invoice number" },
  { key: "phone", label: "Phone", inputMode: "tel", placeholder: "+212 …" },
];

const COLUMNS: { key: ItemKey; label: string; inputMode: "text" | "decimal"; className: string }[] = [
  { key: "description", label: "Description", inputMode: "text", className: "col-span-5 sm:col-span-1" },
  { key: "qty", label: "Qty", inputMode: "decimal", className: "col-span-2 sm:col-span-1" },
  { key: "unitPrice", label: "Unit price", inputMode: "decimal", className: "col-span-2 sm:col-span-1" },
  { key: "amount", label: "Amount", inputMode: "decimal", className: "col-span-2 sm:col-span-1" },
];

const ROW = "grid grid-cols-6 gap-2 sm:grid-cols-[minmax(0,2.4fr)_minmax(0,0.8fr)_minmax(0,1fr)_minmax(0,1fr)_2.25rem]";

function Hint({
  id,
  found,
  changed,
  onRestore,
  empty = "Not found by the machine. Type it in.",
}: {
  id: string;
  found: string | null;
  changed: boolean;
  onRestore: () => void;
  empty?: string;
}) {
  return (
    <p id={id} className="mt-1.5 flex items-center gap-2 text-xs text-muted">
      {found === null ? (
        <span>{empty}</span>
      ) : changed ? (
        <>
          <span className="truncate">Edited. Machine found “{found}”</span>
          <button type="button" onClick={onRestore} className="shrink-0 rounded-md text-fg underline underline-offset-4">
            Restore
          </button>
        </>
      ) : (
        <>
          <span aria-hidden="true" className="size-1.5 rounded-full bg-ring" />
          <span>Machine found</span>
        </>
      )}
    </p>
  );
}

function Errors({ id, errors }: { id: string; errors: string[] }) {
  if (!errors.length) return null;
  return (
    <p id={id} role="alert" className="mt-1.5 text-xs text-danger">
      {errors.join(" ")}
    </p>
  );
}

function ItemsTable({ errors }: { errors: string[] }) {
  const { details, scan, editItem, addItem, removeItem, restoreItems } = useScan();
  const focusNew = useRef(false);
  const items = details.items;
  const found = scan?.fields?.details?.items ?? [];
  const same =
    found.length === items.length &&
    found.every(
      (row, index) =>
        (row.description ?? "") === items[index].description &&
        (row.qty ?? "") === items[index].qty &&
        (row.unitPrice ?? "") === items[index].unitPrice &&
        (row.amount ?? "") === items[index].amount,
    );
  const count = items.filter(hasItemValue).length;

  const last = items[items.length - 1]?.id;

  useEffect(() => {
    if (!focusNew.current || last === undefined) return;
    focusNew.current = false;
    document.getElementById(`item-${last}-description`)?.focus();
  }, [last]);

  function add() {
    focusNew.current = true;
    addItem();
  }

  function onEnter(event: React.KeyboardEvent<HTMLInputElement>, index: number, key: ItemKey) {
    if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
    event.preventDefault();
    const next = items[index + 1];
    if (next) document.getElementById(`item-${next.id}-${key}`)?.focus();
    else if (hasItemValue(items[index])) add();
  }

  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between gap-3">
        <span id="items-label" className="text-xs text-muted">
          Line items
        </span>
        <span className="text-xs text-muted tabular-nums">{count ? `${count} ${count === 1 ? "line" : "lines"}` : ""}</span>
      </div>
      {items.length > 0 && (
        <div role="group" aria-labelledby="items-label" className="space-y-2">
          <div aria-hidden="true" className={cx(ROW, "hidden text-xs text-muted sm:grid")}>
            {COLUMNS.map((column) => (
              <span key={column.key}>{column.label}</span>
            ))}
            <span />
          </div>
          {items.map((item: DraftItem, index) => (
            <div key={item.id} className={ROW}>
              {COLUMNS.map((column) => (
                <input
                  key={column.key}
                  id={`item-${item.id}-${column.key}`}
                  type="text"
                  dir="auto"
                  autoComplete="off"
                  inputMode={column.inputMode}
                  placeholder={column.label}
                  aria-label={`Line ${index + 1} ${column.label.toLowerCase()}`}
                  value={item[column.key]}
                  onChange={(event) => editItem(item.id, column.key, event.target.value)}
                  onKeyDown={(event) => onEnter(event, index, column.key)}
                  aria-invalid={errors.length > 0 && errors.some((message) => message.startsWith(`Item ${index + 1} `))}
                  className={cx("field", column.className, column.key !== "description" && "tabular-nums")}
                />
              ))}
              <button
                type="button"
                onClick={() => removeItem(item.id)}
                aria-label={`Remove line ${index + 1}`}
                className="col-span-1 grid size-9 place-items-center rounded-md text-muted hover:bg-danger/10 hover:text-danger sm:col-span-1"
              >
                <CloseIcon />
              </button>
            </div>
          ))}
        </div>
      )}
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        <Button onClick={add}>Add line</Button>
        <Hint
          id="items-hint"
          found={found.length ? `${found.length} ${found.length === 1 ? "line" : "lines"}` : null}
          changed={!same}
          onRestore={restoreItems}
          empty="Not found by the machine. Add the lines you need."
        />
      </div>
      <Errors id="items-error" errors={errors} />
    </div>
  );
}

export function DetailsSection() {
  const { scan, details, errors, editDetail } = useScan();
  const panel = useId();
  const [open, setOpen] = useState(false);
  const machine = scan?.fields?.details ?? null;
  const warnings = machine?.warnings ?? [];
  const foundCount = machine ? FIELDS.filter(({ key }) => (machine[key] ?? "") !== "").length + (machine.items.length ? 1 : 0) : 0;
  const detailErrors = errors.filter((message) => detailErrorKey(message) !== undefined);
  const expanded = open || detailErrors.length > 0;
  const errorsFor = (key: string) => errors.filter((message) => detailErrorKey(message) === key);

  return (
    <div>
      {warnings.length > 0 && (
        <ul className="mb-3 space-y-1 rounded-md border border-line px-3 py-2 text-xs text-muted">
          {warnings.map((warning) => (
            <li key={warning} className="flex items-start gap-2">
              <AlertIcon className="mt-0.5 size-3.5 shrink-0" />
              <span>{warning}</span>
            </li>
          ))}
        </ul>
      )}
      <button
        type="button"
        onClick={() => setOpen(!expanded)}
        aria-expanded={expanded}
        aria-controls={panel}
        className="flex w-full items-center justify-between gap-3 rounded-md border border-line px-3 py-2 text-left text-sm hover:bg-raised"
      >
        <span className="flex items-center gap-2">
          More details
          {foundCount > 0 && (
            <span
              aria-label={`${foundCount} found by the machine`}
              className="rounded-full border border-line px-1.5 text-[11px] text-muted tabular-nums"
            >
              {foundCount}
            </span>
          )}
        </span>
        <ChevronDownIcon className={cx("size-4 text-muted transition", expanded && "rotate-180")} />
      </button>
      <div id={panel} hidden={!expanded} className="mt-4 space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          {FIELDS.map((field) => {
            const found = machine?.[field.key] || null;
            const fieldErrors = errorsFor(field.key);
            const id = `detail-${field.key}`;
            return (
              <div key={field.key} className="min-w-0">
                <label htmlFor={id} className="mb-1.5 block text-xs text-muted">
                  {field.label}
                </label>
                <input
                  id={id}
                  type="text"
                  dir="auto"
                  autoComplete="off"
                  inputMode={field.inputMode}
                  placeholder={field.placeholder}
                  value={details[field.key]}
                  onChange={(event) => editDetail(field.key, event.target.value)}
                  aria-invalid={fieldErrors.length > 0}
                  aria-describedby={`${id}-hint${fieldErrors.length ? ` ${id}-error` : ""}`}
                  className={cx("field", field.key !== "invoiceNo" && "tabular-nums")}
                />
                <Hint
                  id={`${id}-hint`}
                  found={found}
                  changed={found !== null && details[field.key] !== found}
                  onRestore={() => editDetail(field.key, found ?? "")}
                />
                <Errors id={`${id}-error`} errors={fieldErrors} />
              </div>
            );
          })}
        </div>
        <ItemsTable errors={errorsFor("items")} />
      </div>
    </div>
  );
}
