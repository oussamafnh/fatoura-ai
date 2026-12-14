"use client";

import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { cx } from "@/lib/cx";

type Props = {
  open: boolean;
  anchor: React.RefObject<HTMLElement | null>;
  onClose: () => void;
  matchWidth?: boolean;
  className?: string;
  children: React.ReactNode;
  label?: string;
  role?: "dialog";
};

const GAP = 6;
const EDGE = 8;

const never = () => () => {};

export function Popover({ open, anchor, onClose, matchWidth = false, className, children, label, role }: Props) {
  const mounted = useSyncExternalStore(never, () => true, () => false);
  const panel = useRef<HTMLDivElement | null>(null);
  const [attached, setAttached] = useState(false);
  const attach = useCallback((node: HTMLDivElement | null) => {
    panel.current = node;
    setAttached(node !== null);
  }, []);

  useLayoutEffect(() => {
    const node = panel.current;
    if (!open || !attached || !node) return;
    function place() {
      const target = anchor.current;
      if (!target || !node) return;
      const bounds = target.getBoundingClientRect();
      const viewWidth = document.documentElement.clientWidth;
      const viewHeight = window.innerHeight;
      if (matchWidth) node.style.minWidth = `${bounds.width}px`;
      const width = node.offsetWidth;
      const height = node.scrollHeight + 2;
      const below = viewHeight - bounds.bottom - GAP - EDGE;
      const above = bounds.top - GAP - EDGE;
      const down = height <= below || below >= above;
      const fits = height <= Math.max(below, above);
      const room = fits ? (down ? below : above) : viewHeight - EDGE * 2;
      const shown = Math.min(height, room);
      const top = down ? bounds.bottom + GAP : bounds.top - GAP - shown;
      node.style.maxHeight = `${room}px`;
      node.style.top = `${Math.max(EDGE, Math.min(top, viewHeight - shown - EDGE))}px`;
      node.style.left = `${Math.max(EDGE, Math.min(bounds.left, viewWidth - width - EDGE))}px`;
    }
    place();
    const observer = new ResizeObserver(place);
    observer.observe(node);
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open, attached, anchor, matchWidth]);

  useEffect(() => {
    if (!open) return;
    function outside(event: PointerEvent) {
      const node = event.target as Node;
      if (!panel.current?.contains(node) && !anchor.current?.contains(node)) onClose();
    }
    function escape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      onClose();
      anchor.current?.focus();
    }
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("keydown", escape, true);
    return () => {
      document.removeEventListener("pointerdown", outside, true);
      document.removeEventListener("keydown", escape, true);
    };
  }, [open, anchor, onClose]);

  if (!mounted) return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          ref={attach}
          role={role}
          aria-label={label}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.12 }}
          className={cx("fixed top-0 left-0 z-40 overflow-auto rounded-md border border-line bg-surface text-fg shadow-[0_8px_24px_#0009]", className)}
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
