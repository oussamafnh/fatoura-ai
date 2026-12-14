"use client";

import { useEffect, useRef, useState } from "react";
import { UploadIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { cx } from "@/lib/cx";

export function Dropzone({ onFile }: { onFile: (file: File) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const depth = useRef(0);
  const [over, setOver] = useState(false);

  useEffect(() => {
    const block = (event: DragEvent) => event.preventDefault();
    function paste(event: ClipboardEvent) {
      const file = event.clipboardData?.files[0];
      if (file) onFile(file);
    }
    window.addEventListener("dragover", block);
    window.addEventListener("drop", block);
    window.addEventListener("paste", paste);
    return () => {
      window.removeEventListener("dragover", block);
      window.removeEventListener("drop", block);
      window.removeEventListener("paste", paste);
    };
  }, [onFile]);

  function pick(files: FileList | null) {
    const file = files?.[0];
    if (file) onFile(file);
  }

  return (
    <div
      onDragEnter={(event) => {
        event.preventDefault();
        depth.current += 1;
        setOver(true);
      }}
      onDragLeave={() => {
        depth.current -= 1;
        if (depth.current <= 0) setOver(false);
      }}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        depth.current = 0;
        setOver(false);
        pick(event.dataTransfer.files);
      }}
      onClick={() => input.current?.click()}
      className={cx(
        "flex h-full cursor-pointer flex-col items-center justify-center overflow-hidden rounded-md border border-dashed bg-surface px-6 py-6 text-center",
        over ? "border-ring bg-raised" : "border-line hover:border-line-strong",
      )}
    >
      <span className="grid size-12 place-items-center rounded-md border border-line bg-bg">
        <UploadIcon className="size-5" />
      </span>
      <h2 className="mt-5 text-base font-semibold tracking-tight" aria-live="polite">
        {over ? "Release to start reading" : "Drop a receipt or invoice"}
      </h2>
      <p className="mt-1 text-sm text-muted">JPG, PNG or PDF, up to 20 MB. You can also paste an image.</p>
      <Button
        variant="primary"
        className="mt-6"
        onClick={(event) => {
          event.stopPropagation();
          input.current?.click();
        }}
      >
        Scan a receipt
      </Button>
      <input
        ref={input}
        type="file"
        accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
        aria-label="Receipt file"
        tabIndex={-1}
        className="sr-only"
        onClick={(event) => event.stopPropagation()}
        onChange={(event) => {
          pick(event.target.files);
          event.target.value = "";
        }}
      />
    </div>
  );
}
