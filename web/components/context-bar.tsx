"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSyncExternalStore } from "react";
import { api } from "@/lib/api";
import { receiptsVersion, subscribeReceipts } from "@/lib/receipts-signal";
import { useResource } from "@/lib/use-resource";
import { AlertIcon } from "./icons";
import { NAV } from "./nav";
import { useScan } from "./scan/scan-provider";

function LiveContext() {
  const { phase } = useScan();
  const version = useSyncExternalStore(subscribeReceipts, receiptsVersion, () => 0);
  const receipts = useResource(`context|${version}`, api.listReceipts);
  const running = phase === "uploading" || phase === "working";
  const waiting = phase === "review" || phase === "saving";
  const total = receipts.data?.length;
  const state = running ? "running" : waiting ? "waiting" : total === undefined || receipts.error ? null : "count";
  const label = {
    running: "Scan in progress, open the scan page",
    waiting: "A scan is ready to review",
    count: `${total} saved receipts`,
  };

  if (!state) return null;

  return (
    <Link
      href={state === "count" ? "/receipts" : "/scan"}
      aria-label={label[state]}
      className="flex shrink-0 items-center gap-1.5 rounded-full border border-line px-2 py-0.5 text-xs whitespace-nowrap text-muted tabular-nums hover:text-fg"
    >
      {state !== "count" && <span className="size-1.5 rounded-full bg-ring" />}
      {state === "running" && "Scanning"}
      {state === "waiting" && "Review"}
      {state === "count" && (
        <span>
          {total}
          <span className="max-sm:hidden"> saved</span>
        </span>
      )}
    </Link>
  );
}

export function ContextBar() {
  const pathname = usePathname();
  const page = NAV.find((item) => item.href === pathname);
  const Icon = page?.icon ?? AlertIcon;
  const label = page?.label ?? "Not found";

  return (
    <div className="flex min-w-0 flex-1 items-center gap-2.5">
      <Icon className="size-4 shrink-0 text-muted max-[359px]:hidden" />
      <nav aria-label="Breadcrumb" className="min-w-0">
        <ol className="flex items-center gap-2 text-sm">
          <li className="hidden items-center gap-2 text-muted sm:flex">
            <Link href="/" className="rounded-md hover:text-fg">
              FatouraAI
            </Link>
            <span aria-hidden="true">/</span>
          </li>
          <li aria-current="page" className="truncate font-semibold">
            {label}
          </li>
        </ol>
      </nav>
      <LiveContext />
    </div>
  );
}
