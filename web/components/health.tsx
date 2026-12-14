"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";

type Status = "checking" | "online" | "offline";

type HealthValue = { status: Status; database: string | null; epoch: number; refresh: () => void };

const HealthContext = createContext<HealthValue | null>(null);

export function HealthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<{ status: Status; database: string | null; epoch: number }>({
    status: "checking",
    database: null,
    epoch: 0,
  });
  const checking = useRef(false);

  const refresh = useCallback(() => {
    if (checking.current) return;
    checking.current = true;
    api
      .health(AbortSignal.timeout(5000))
      .then(
        (health) =>
          setState((previous) => ({
            status: health.ok ? "online" : "offline",
            database: health.database,
            epoch: previous.status === "offline" && health.ok ? previous.epoch + 1 : previous.epoch,
          })),
        () => setState((previous) => ({ ...previous, status: "offline" })),
      )
      .finally(() => {
        checking.current = false;
      });
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 8000);
    return () => clearInterval(timer);
  }, [refresh]);

  const value = useMemo(() => ({ ...state, refresh }), [state, refresh]);

  return <HealthContext value={value}>{children}</HealthContext>;
}

export function useHealth() {
  const value = useContext(HealthContext);
  if (!value) throw new Error("useHealth requires HealthProvider");
  return value;
}
