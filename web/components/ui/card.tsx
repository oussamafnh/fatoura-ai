import { cx } from "@/lib/cx";

export function Card({ children, className }: { children: React.ReactNode; className?: string }) {
  return <section className={cx("min-w-0 rounded-md border border-line bg-surface p-4", className)}>{children}</section>;
}

export function CardTitle({ children, aside }: { children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <div className="mb-3 flex items-baseline justify-between gap-3">
      <h2 className="text-[13px] font-semibold">{children}</h2>
      {aside && <span className="text-xs text-muted">{aside}</span>}
    </div>
  );
}
