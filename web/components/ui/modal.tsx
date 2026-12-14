"use client";

import { useEffect, useRef } from "react";
import { cx } from "@/lib/cx";

type Props = { open: boolean; onClose: () => void; label: string; className?: string; children: React.ReactNode };

export function Modal({ open, onClose, label, className, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-label={label}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      className={cx("modal", className)}
    >
      {open && children}
    </dialog>
  );
}
