"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { cx } from "@/lib/cx";
import type { LocatedField } from "@/lib/locate-fields";
import { FieldOverlay } from "./field-overlay";
import { GenerationVeil } from "./generation-veil";

type Props = {
  sources: (string | null)[];
  fileName: string;
  fields: LocatedField[];
  status: string | null;
  footer: React.ReactNode;
};

type Size = { width: number; height: number };

export function ReceiptViewer({ sources, fileName, fields, status, footer }: Props) {
  const stage = useRef<HTMLDivElement>(null);
  const [area, setArea] = useState<Size>({ width: 0, height: 0 });
  const [natural, setNatural] = useState<(Size & { src: string }) | null>(null);
  const [failed, setFailed] = useState<string[]>([]);
  const current = sources.find((url): url is string => url !== null && !failed.includes(url)) ?? null;
  const working = status !== null;
  const picture = useRef<HTMLImageElement>(null);
  const [covered, setCovered] = useState(working);
  if (working && !covered) setCovered(true);
  const uncover = useCallback(() => setCovered(false), []);
  const soften = useCallback((pixels: number) => {
    if (picture.current) picture.current.style.filter = pixels ? `blur(${pixels}px)` : "";
  }, []);

  useEffect(() => {
    const node = stage.current;
    if (!node) return;
    const observer = new ResizeObserver(([entry]) =>
      setArea({ width: entry.contentRect.width, height: entry.contentRect.height }),
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  const loaded = natural !== null && natural.src === current ? natural : null;
  const shape = loaded ?? { width: 3, height: 4 };
  const scale = Math.min(area.width / shape.width, area.height / shape.height) || 0;
  const width = Math.floor(shape.width * scale);
  const height = Math.floor(shape.height * scale);

  return (
    <figure className="flex h-full min-h-0 flex-col items-center gap-2">
      <p aria-hidden="true" className="h-5 shrink-0 text-sm font-medium">
        <span className={cx(covered && "shimmer")}>{status ?? (covered ? "Reading receipt" : "Receipt read")}</span>
      </p>
      <div ref={stage} className="relative min-h-0 w-full flex-1">
        <div className="absolute inset-0 flex items-center justify-center">
          <div style={{ width, height }} className="relative shrink-0">
            <div className="absolute inset-0 overflow-hidden rounded-md border border-line bg-raised">
              {current && (
                <img
                  key={current}
                  ref={picture}
                  src={current}
                  alt={`Receipt ${fileName}`}
                  onLoad={(event) =>
                    setNatural({
                      src: current,
                      width: event.currentTarget.naturalWidth,
                      height: event.currentTarget.naturalHeight,
                    })
                  }
                  onError={() => setFailed((list) => [...list, current])}
                  className={cx("absolute inset-0 size-full object-contain", !loaded && "opacity-0")}
                />
              )}
              {!current && !working && (
                <p className="grid size-full place-items-center p-4 text-center text-sm text-muted">
                  The image could not be loaded.
                </p>
              )}
              {covered && (working || current !== null) && (
                <GenerationVeil reveal={!working && loaded !== null} onBlur={soften} onDone={uncover} />
              )}
            </div>
            {!covered && loaded && <FieldOverlay fields={fields} scale={width / loaded.width} />}
          </div>
        </div>
      </div>
      <figcaption className="flex h-7 max-w-full shrink-0 items-center gap-2 text-xs text-muted">{footer}</figcaption>
    </figure>
  );
}
