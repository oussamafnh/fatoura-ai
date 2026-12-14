import { cx } from "@/lib/cx";

type Props = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  busy?: boolean;
};

const variants = {
  primary: "border-primary bg-primary text-primary-fg hover:opacity-90",
  secondary: "border-line bg-surface hover:bg-raised",
  ghost: "border-transparent text-muted hover:bg-raised hover:text-fg",
  danger: "border-line bg-surface text-danger hover:bg-raised",
};

export function Button({ variant = "secondary", busy = false, disabled, className, type = "button", ...props }: Props) {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={cx(
        "inline-flex h-8 items-center justify-center gap-2 rounded-md border px-3.5 text-sm font-medium whitespace-nowrap disabled:pointer-events-none disabled:opacity-50",
        variants[variant],
        className,
      )}
      {...props}
    />
  );
}
