"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useHealth } from "@/components/health";
import { OfflineError } from "./api";

type State<T> = { id: string; data?: T; error: Error | null };

export function useResource<T>(key: string, load: (signal: AbortSignal) => Promise<T>) {
  const { epoch, refresh } = useHealth();
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<State<T>>({ id: "", error: null });
  const loadRef = useRef(load);
  const id = `${key}|${epoch}|${version}`;

  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    const controller = new AbortController();
    loadRef.current(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ id, data, error: null });
      },
      (error: Error) => {
        if (controller.signal.aborted) return;
        if (error instanceof OfflineError) refresh();
        setState((previous) => ({ id, data: previous.data, error }));
      },
    );
    return () => controller.abort();
  }, [id, refresh]);

  const reload = useCallback(() => {
    setVersion((v) => v + 1);
    refresh();
  }, [refresh]);

  return { data: state.data, error: state.id === id ? state.error : null, loading: state.id !== id, reload };
}
