"use client";

import { animate, useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";

export function CountUp({ value, format }: { value: number; format: (value: number) => string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const current = useRef(0);
  const reduced = useReducedMotion();

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const write = (next: number) => {
      current.current = next;
      node.textContent = format(next);
    };
    if (reduced || current.current === value) {
      write(value);
      return;
    }
    const controls = animate(current.current, value, { duration: 1.1, ease: [0.16, 1, 0.3, 1], onUpdate: write });
    return () => controls.stop();
  }, [value, format, reduced]);

  return (
    <>
      <span ref={ref} aria-hidden="true" />
      <span className="sr-only">{format(value)}</span>
    </>
  );
}
