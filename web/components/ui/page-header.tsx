import { cx } from "@/lib/cx";

type Props = { title: string; description: string; children?: React.ReactNode; className?: string };

export function PageHeader({ title, description, children, className }: Props) {
  return (
    <header className={cx("flex flex-wrap items-end justify-between gap-4", className ?? "mb-8")}>
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-1 text-sm text-muted">{description}</p>
      </div>
      {children}
    </header>
  );
}
