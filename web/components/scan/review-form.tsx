"use client";

import Link from "next/link";
import { AlertIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { DateInput } from "@/components/ui/date-picker";
import { Listbox } from "@/components/ui/listbox";
import { CURRENCIES } from "@/lib/api";
import { cx } from "@/lib/cx";
import { DetailsSection } from "./details-section";
import { detailErrorKey, useScan, type Draft } from "./scan-provider";

const FIELDS = [
  { key: "vendor", label: "Vendor", inputMode: "text", placeholder: "Shop or company name" },
  { key: "date", label: "Date", inputMode: "text", placeholder: "YYYY-MM-DD" },
  { key: "total", label: "Total", inputMode: "decimal", placeholder: "0.00" },
] as const;

type Key = keyof Draft;

const keyOf = (message: string): Key | undefined =>
  detailErrorKey(message) ? undefined : (["currency", "vendor", "date", "total"] as const).find((key) => message.toLowerCase().includes(key));

function ErrorText({ id, errors }: { id: string; errors: string[] }) {
  if (!errors.length) return null;
  return (
    <p id={id} role="alert" className="mt-1.5 text-xs text-danger">
      {errors.join(" ")}
    </p>
  );
}

export function ReviewForm() {
  const { scan, draft, errors, phase, edit, save, reset } = useScan();
  const saving = phase === "saving";
  const duplicates = scan?.duplicateOf ?? [];
  const general = errors.filter((message) => !keyOf(message) && !detailErrorKey(message));
  const errorsFor = (key: Key) => errors.filter((message) => keyOf(message) === key);
  const foundCurrency = scan?.fields?.currency ?? null;

  return (
    <Card>
      <CardTitle aside="Check before saving">Review</CardTitle>
      {duplicates.length > 0 && (
        <div role="alert" className="mb-4 flex gap-3 rounded-md border border-warn/40 bg-warn/10 p-3 text-sm">
          <AlertIcon className="mt-0.5 size-4 shrink-0 text-warn" />
          <p>
            Possible duplicate of receipt {duplicates.map((id) => `#${id}`).join(", ")}.{" "}
            <Link href="/receipts" className="underline underline-offset-4">
              Check your receipts
            </Link>
          </p>
        </div>
      )}
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          save();
        }}
        className="space-y-4"
      >
        {FIELDS.map((field) => {
          const found = scan?.fields?.[field.key] ?? null;
          const changed = found !== null && draft[field.key] !== found;
          const fieldErrors = errorsFor(field.key);
          const control = {
            id: field.key,
            dir: "auto",
            autoComplete: "off",
            inputMode: field.inputMode,
            placeholder: field.placeholder,
            value: draft[field.key],
            "aria-invalid": fieldErrors.length > 0,
            "aria-describedby": `${field.key}-hint${fieldErrors.length ? ` ${field.key}-error` : ""}`,
          };
          return (
            <div key={field.key}>
              <label htmlFor={field.key} className="mb-1.5 block text-xs text-muted">
                {field.label}
              </label>
              {field.key === "date" ? (
                <DateInput {...control} onChange={(value) => edit(field.key, value)} className="tabular-nums" />
              ) : (
                <input
                  {...control}
                  type="text"
                  onChange={(event) => edit(field.key, event.target.value)}
                  className={cx("field", field.key !== "vendor" && "tabular-nums")}
                />
              )}
              <p id={`${field.key}-hint`} className="mt-1.5 flex items-center gap-2 text-xs text-muted">
                {found === null ? (
                  <span>Not found by the machine. Type it in.</span>
                ) : changed ? (
                  <>
                    <span className="truncate">Edited. Machine found “{found}”</span>
                    <button type="button" onClick={() => edit(field.key, found)} className="shrink-0 rounded-md text-fg underline underline-offset-4">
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
              <ErrorText id={`${field.key}-error`} errors={fieldErrors} />
            </div>
          );
        })}
        <div>
          <span id="currency-label" className="mb-1.5 block text-xs text-muted">
            Currency
          </span>
          <Listbox
            labelledBy="currency-label"
            value={draft.currency}
            options={CURRENCIES}
            onChange={(value) => edit("currency", value)}
            invalid={errorsFor("currency").length > 0}
            describedBy={errorsFor("currency").length > 0 ? "currency-hint currency-error" : "currency-hint"}
            className="w-full"
          />
          <p id="currency-hint" className="mt-1.5 flex items-center gap-2 text-xs text-muted">
            {draft.currency !== (foundCurrency ?? "MAD") ? (
              <>
                <span className="truncate">
                  Edited. {foundCurrency ? `Machine found “${foundCurrency}”` : "Assumed MAD"}
                </span>
                <button
                  type="button"
                  onClick={() => edit("currency", foundCurrency ?? "MAD")}
                  className="shrink-0 rounded-md text-fg underline underline-offset-4"
                >
                  Restore
                </button>
              </>
            ) : foundCurrency ? (
              <>
                <span aria-hidden="true" className="size-1.5 rounded-full bg-ring" />
                <span>Machine found</span>
              </>
            ) : (
              <span>Not found, assumed MAD</span>
            )}
          </p>
          <ErrorText id="currency-error" errors={errorsFor("currency")} />
        </div>
        <DetailsSection />
        {general.length > 0 && (
          <ul role="alert" className="space-y-1 text-sm text-danger">
            {general.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap items-center gap-3 pt-2">
          <Button variant="primary" type="submit" busy={saving}>
            {saving ? "Saving…" : duplicates.length ? "Save anyway" : "Save receipt"}
          </Button>
          <Button variant="ghost" onClick={reset} disabled={saving}>
            Discard
          </Button>
        </div>
      </form>
    </Card>
  );
}
