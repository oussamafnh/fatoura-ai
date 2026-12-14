"use client";

import { useMemo } from "react";
import { useHealth } from "@/components/health";
import { AlertIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState } from "@/components/ui/states";
import { API_URL, fileUrl } from "@/lib/api";
import { cx } from "@/lib/cx";
import { locateFields } from "@/lib/locate-fields";
import { Dropzone } from "./dropzone";
import { ReceiptViewer } from "./receipt-viewer";
import { ReviewForm } from "./review-form";
import { useScan } from "./scan-provider";
import { SuccessCard } from "./success-card";

export function ScanView() {
  const { phase, scan, preview, fileName, errors, connectionLost, upload, reset } = useScan();
  const { status } = useHealth();
  const working = phase === "uploading" || phase === "working";
  const active = phase !== "idle" && phase !== "failed";
  const image = scan?.imageUrl ? fileUrl(scan.imageUrl) : null;
  const fields = useMemo(() => (scan ? locateFields(scan.fields, scan.ocrLines) : []), [scan]);
  const name = scan?.fileName ?? fileName;
  const pages = scan?.pageCount ?? 1;
  const progress = !working
    ? null
    : connectionLost
      ? "Reconnecting"
      : phase === "uploading"
        ? "Uploading"
        : scan?.status === "queued"
          ? "Waiting in queue"
          : "Reading receipt";
  const announcement = progress ?? (phase === "review" ? "Receipt read. Check the fields, then save." : "");

  return (
    <div
      className={cx(
        "flex flex-col",
        phase === "idle" && "h-[calc(100dvh-7.5rem)] min-h-[24rem] sm:h-[calc(100dvh-8.5rem)]",
        active && "md:h-[calc(100dvh-8.5rem)] md:min-h-[24rem]",
      )}
    >
      <PageHeader title="Scan" description="Upload a receipt, check what the machine read, then save it." className="mb-4 [@media(max-height:700px)]:[&_p]:hidden" />
      <p role="status" className="sr-only">
        {announcement}
      </p>

      {phase === "idle" && (
        <>
          {status === "offline" && (
            <p role="alert" className="mb-4 flex items-center gap-3 rounded-md border border-warn/40 bg-warn/10 p-3 text-sm">
              <AlertIcon className="size-4 shrink-0 text-warn" />
              The API at {API_URL} is offline. Start it before uploading.
            </p>
          )}
          {errors.length > 0 && (
            <ul role="alert" className="mb-4 rounded-md border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
              {errors.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          )}
          <div className="min-h-0 flex-1">
            <Dropzone onFile={upload} />
          </div>
        </>
      )}

      {phase === "failed" && (
        <div role="alert">
          <EmptyState icon={<AlertIcon className="size-5 text-danger" />} title="The scan failed" description={errors.join(" ")}>
            <Button variant="primary" onClick={reset}>Scan another file</Button>
          </EmptyState>
        </div>
      )}

      {active && (
        <div
          className={cx(
            "grid min-h-0 flex-1 grid-cols-1 gap-4 md:grid-rows-[minmax(0,1fr)]",
            !working && "md:grid-cols-[minmax(0,1fr)_minmax(17rem,23rem)]",
          )}
        >
          <div className="h-[75dvh] min-h-0 min-w-0 md:h-auto">
            <ReceiptViewer
              sources={[preview, image]}
              fileName={name}
              fields={fields}
              status={progress}
              footer={
                working ? (
                  <button type="button" onClick={reset} className="rounded-md px-3 py-1 hover:bg-raised hover:text-fg">
                    Cancel
                  </button>
                ) : (
                  <>
                    <span className="truncate font-mono">{name}</span>
                    {pages > 1 && <span className="shrink-0">Page 1 of {pages}</span>}
                  </>
                )
              }
            />
          </div>
          {!working && (
            <div className="min-h-0 min-w-0 md:overflow-x-hidden md:overflow-y-auto md:p-0.5">
              {(phase === "review" || phase === "saving") && scan && <ReviewForm />}
              {phase === "saved" && <SuccessCard />}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
