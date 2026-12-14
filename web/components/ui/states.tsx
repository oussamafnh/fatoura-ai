"use client";

import { AlertIcon } from "@/components/icons";
import { API_URL, OfflineError } from "@/lib/api";
import { Button } from "./button";

type EmptyProps = { icon: React.ReactNode; title: string; description: string; children?: React.ReactNode };

export function EmptyState({ icon, title, description, children }: EmptyProps) {
  return (
    <div className="flex flex-col items-center rounded-md border border-dashed border-line px-6 py-16 text-center">
      <span className="mb-4 grid size-10 place-items-center rounded-md border border-line bg-surface">{icon}</span>
      <h2 className="font-medium">{title}</h2>
      <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>
      {children && <div className="mt-6 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry: () => void }) {
  const offline = error instanceof OfflineError;
  return (
    <div role="alert">
      <EmptyState
        icon={<AlertIcon className="size-5 text-warn" />}
        title={offline ? "The API is offline" : "Something went wrong"}
        description={
          offline
            ? `No answer from ${API_URL}. Start the API server; this page reconnects on its own.`
            : error.message
        }
      >
        <Button onClick={onRetry}>Retry now</Button>
      </EmptyState>
    </div>
  );
}

export function Skeleton({ className }: { className: string }) {
  return <div aria-hidden="true" className={`animate-pulse rounded-md bg-raised ${className}`} />;
}
