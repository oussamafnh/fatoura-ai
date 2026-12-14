"use client";

import { useSyncExternalStore } from "react";

type Theme = "dark" | "light";

const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

const snapshot = (): Theme => (document.documentElement.classList.contains("light") ? "light" : "dark");

function apply(theme: Theme) {
  document.documentElement.classList.toggle("light", theme === "light");
  try {
    localStorage.setItem("theme", theme);
  } catch {}
  listeners.forEach((listener) => listener());
}

export function toggleTheme() {
  const next: Theme = snapshot() === "light" ? "dark" : "light";
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduced || !("startViewTransition" in document)) {
    apply(next);
    return;
  }
  document.startViewTransition(() => apply(next)).ready.catch(() => {});
}

export function useTheme() {
  return useSyncExternalStore(subscribe, snapshot, (): Theme => "dark");
}
