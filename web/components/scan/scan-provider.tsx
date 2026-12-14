"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, OfflineError, type Receipt, type Scan } from "@/lib/api";

export type Draft = { vendor: string; date: string; total: string; currency: string };

export type Phase = "idle" | "uploading" | "working" | "review" | "saving" | "saved" | "failed";

type State = {
  phase: Phase;
  fileName: string;
  preview: string | null;
  scan: Scan | null;
  draft: Draft;
  errors: string[];
  connectionLost: boolean;
  receipt: Receipt | null;
};

type ScanValue = State & {
  upload: (file: File) => void;
  edit: (key: keyof Draft, value: string) => void;
  save: () => void;
  reset: () => void;
};

const MAX_BYTES = 20 * 1024 * 1024;

const initial: State = {
  phase: "idle",
  fileName: "",
  preview: null,
  scan: null,
  draft: { vendor: "", date: "", total: "", currency: "MAD" },
  errors: [],
  connectionLost: false,
  receipt: null,
};

function withScan(state: State, scan: Scan): State {
  const next = { ...state, scan, connectionLost: false };
  if (scan.status === "error")
    return { ...next, phase: "failed", errors: [scan.error || "The scan failed without a message."] };
  if (scan.status !== "done") return { ...next, phase: "working" };
  return {
    ...next,
    phase: "review",
    draft: {
      vendor: scan.fields?.vendor ?? "",
      date: scan.fields?.date ?? "",
      total: scan.fields?.total ?? "",
      currency: "MAD",
    },
  };
}

const messages = (error: unknown) => {
  if (error instanceof ApiError) return error.errors;
  if (error instanceof OfflineError) return ["The API is offline. Start it, then try again."];
  return ["Something unexpected happened. Try again."];
};

const ScanContext = createContext<ScanValue | null>(null);

export function ScanProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<State>(initial);
  const run = useRef(0);
  const preview = useRef<string | null>(null);

  const releasePreview = useCallback(() => {
    if (preview.current) URL.revokeObjectURL(preview.current);
    preview.current = null;
  }, []);

  const reset = useCallback(() => {
    run.current += 1;
    releasePreview();
    setState(initial);
  }, [releasePreview]);

  const upload = useCallback(
    async (file: File) => {
      const id = ++run.current;
      releasePreview();
      const problem = !/\.(jpe?g|png|pdf)$/i.test(file.name)
        ? "Use a JPG, PNG or PDF file."
        : file.size > MAX_BYTES
          ? "The file is larger than 20 MB."
          : null;
      if (problem) {
        setState({ ...initial, errors: [problem] });
        return;
      }
      preview.current = /\.pdf$/i.test(file.name) ? null : URL.createObjectURL(file);
      setState({ ...initial, phase: "uploading", fileName: file.name, preview: preview.current });
      try {
        const scan = await api.createScan(file);
        if (id === run.current) setState((previous) => withScan(previous, scan));
      } catch (error) {
        if (id === run.current) setState({ ...initial, errors: messages(error) });
      }
    },
    [releasePreview],
  );

  const scanId = state.scan?.id;
  const polling = state.phase === "working";

  useEffect(() => {
    if (!polling || !scanId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll(id: string) {
      try {
        const scan = await api.getScan(id, controller.signal);
        if (controller.signal.aborted) return;
        setState((previous) => withScan(previous, scan));
        if (scan.status === "done" || scan.status === "error") return;
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 404) {
          setState((previous) => ({
            ...previous,
            phase: "failed",
            errors: ["The API no longer has this scan. Upload the file again."],
          }));
          return;
        }
        setState((previous) => ({ ...previous, connectionLost: true }));
      }
      timer = setTimeout(poll, 2000, id);
    }
    timer = setTimeout(poll, 2000, scanId);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [polling, scanId]);

  const edit = useCallback((key: keyof Draft, value: string) => {
    setState((previous) => ({
      ...previous,
      draft: { ...previous.draft, [key]: value },
      errors: previous.errors.filter((message) => !message.toLowerCase().includes(key)),
    }));
  }, []);

  const { draft, phase } = state;

  const save = useCallback(async () => {
    if (!scanId || phase !== "review") return;
    const id = run.current;
    setState((previous) => ({ ...previous, phase: "saving", errors: [] }));
    try {
      const receipt = await api.createReceipt({ scanId, ...draft });
      if (id === run.current) setState((previous) => ({ ...previous, phase: "saved", receipt }));
    } catch (error) {
      if (id === run.current) setState((previous) => ({ ...previous, phase: "review", errors: messages(error) }));
    }
  }, [scanId, phase, draft]);

  const value = useMemo(() => ({ ...state, upload, edit, save, reset }), [state, upload, edit, save, reset]);

  return <ScanContext value={value}>{children}</ScanContext>;
}

export function useScan() {
  const value = useContext(ScanContext);
  if (!value) throw new Error("useScan requires ScanProvider");
  return value;
}
