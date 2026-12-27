import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

type Tone =
  | "slate"
  | "coffee"
  | "gold"
  | "ivory"
  | "green"
  | "amber"
  | "red"
  | "blue"
  | "violet";

const toneClasses: Record<Tone, string> = {
  slate: "bg-white/10 text-slate-200 border-white/15",
  coffee: "bg-coffee-700/15 text-coffee-200 border-coffee-500/30",
  gold: "bg-gold-400/15 text-gold-200 border-gold-400/30",
  ivory: "bg-ivory-100 text-espresso border-coffee-200",
  green: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  amber: "bg-amber-400/15 text-amber-200 border-amber-400/30",
  red: "bg-rose-500/15 text-rose-200 border-rose-500/30",
  blue: "bg-coffee-700/15 text-coffee-100 border-coffee-400/30",
  violet: "bg-gold-400/15 text-amber-100 border-gold-400/30",
};

export function Badge({
  children,
  tone = "slate",
  className = "",
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "light" | "outline";
type ButtonSize = "sm" | "md" | "lg";

const variants: Record<ButtonVariant, string> = {
  primary: "bg-coffee-700 text-ivory hover:bg-coffee-800 shadow-gold",
  secondary: "bg-coffee-800 text-ivory hover:bg-coffee-700 border border-ivory/15",
  ghost: "text-ivory/80 hover:text-white hover:bg-white/5",
  danger: "bg-rose-700 text-white hover:bg-rose-600",
  light: "bg-ivory-100 text-espresso hover:bg-white border border-coffee-200",
  outline: "border border-coffee-300 text-coffee-800 hover:bg-coffee-50 bg-transparent",
};

const sizes: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-sm",
  md: "px-4 py-2 text-sm",
  lg: "px-5 py-3 text-base",
};

export function Button({
  children,
  variant = "primary",
  size = "md",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
}) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition focus-ring disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({
  children,
  className = "",
  onClick,
  tone = "dark",
}: {
  children: ReactNode;
  className?: string;
  onClick?: () => void;
  tone?: "dark" | "ivory";
}) {
  const classes =
    tone === "ivory"
      ? "card-ivory text-espresso"
      : "border-coffee-200/15 bg-coffee-900/70 text-ivory shadow-card backdrop-blur";
  return (
    <div
      onClick={onClick}
      className={`rounded-2xl border p-5 transition ${classes} ${
        onClick ? "cursor-pointer hover:border-gold-400/50" : ""
      } ${className}`}
    >
      {children}
    </div>
  );
}

export function CardTitle({
  children,
  action,
  tone = "dark",
}: {
  children: ReactNode;
  action?: ReactNode;
  tone?: "dark" | "ivory";
}) {
  return (
    <div className="mb-4 flex items-center justify-between gap-3">
      <h3 className={`font-display text-lg font-semibold ${tone === "ivory" ? "text-espresso" : "text-ivory"}`}>
        {children}
      </h3>
      {action}
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  tone = "text-ivory",
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: string;
}) {
  return (
    <Card>
      <p className="text-xs font-medium uppercase tracking-wider text-ivory/55">{label}</p>
      <p className={`mt-2 font-display text-3xl font-semibold ${tone}`}>{value}</p>
      {hint ? <p className="mt-1 text-xs text-ivory/45">{hint}</p> : null}
    </Card>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <span
      className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
    />
  );
}

export function EmptyState({
  title,
  hint,
  tone = "dark",
}: {
  title: string;
  hint?: string;
  tone?: "dark" | "ivory";
}) {
  const classes =
    tone === "ivory"
      ? "border-dashed border-coffee-300 bg-white/60 text-espresso"
      : "border-dashed border-ivory/20 bg-coffee-900/40 text-ivory";
  return (
    <div className={`rounded-2xl px-6 py-12 text-center ${classes}`}>
      <p className="font-display text-lg font-semibold">{title}</p>
      {hint ? <p className="mt-1 text-sm opacity-70">{hint}</p> : null}
    </div>
  );
}

export function Progress({ value, className = "" }: { value: number; className?: string }) {
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div className={`h-2 w-full overflow-hidden rounded-full bg-coffee-900/10 ${className}`}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-coffee-500 to-gold-400 transition-all"
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  description,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  description?: string;
}) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    if (open) window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-espresso/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-2xl rounded-2xl border border-coffee-200/15 bg-coffee-900 p-6 shadow-soft">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 className="font-display text-xl font-semibold text-ivory">{title}</h2>
            {description ? <p className="mt-1 text-sm text-ivory/55">{description}</p> : null}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-ivory/60 transition hover:bg-white/5 hover:text-ivory"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-2xl">
        {eyebrow ? (
          <p className="mb-1 text-xs font-semibold uppercase tracking-[0.18em] text-gold-300">{eyebrow}</p>
        ) : null}
        <h1 className="font-display text-3xl font-semibold text-ivory sm:text-4xl">{title}</h1>
        {description ? <p className="mt-2 text-sm text-ivory/55">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function Toggle({
  label,
  description,
  checked,
  onChange,
  disabled,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-3">
      <div>
        <p className="text-sm font-medium text-ivory">{label}</p>
        {description ? <p className="mt-0.5 text-xs text-ivory/45">{description}</p> : null}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative mt-0.5 h-6 w-11 shrink-0 rounded-full transition disabled:opacity-50 ${
          checked ? "bg-coffee-500" : "bg-coffee-700/40"
        }`}
      >
        <span
          className={`absolute top-0.5 h-5 w-5 rounded-full bg-ivory shadow transition-transform ${
            checked ? "translate-x-5" : "translate-x-0.5"
          }`}
        />
      </button>
    </div>
  );
}

export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = `${title} — Luminexus AI`;
  }, [title]);
}
