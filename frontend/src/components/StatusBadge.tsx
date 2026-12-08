import { CheckCircle2, AlertTriangle, Clock } from "lucide-react";

interface StatusBadgeProps {
  variant: "success" | "warning" | "neutral";
  label: string;
}

const VARIANT_STYLES: Record<StatusBadgeProps["variant"], string> = {
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
};

export function StatusBadge({ variant, label }: StatusBadgeProps) {
  const Icon =
    variant === "success"
      ? CheckCircle2
      : variant === "warning"
        ? AlertTriangle
        : Clock;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${VARIANT_STYLES[variant]}`}
    >
      <Icon className="h-3.5 w-3.5" />
      {label}
    </span>
  );
}
