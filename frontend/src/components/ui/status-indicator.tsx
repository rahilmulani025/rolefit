import { AlertCircle, AlertTriangle, CheckCircle2, Clock, Info } from "lucide-react";
import { cn } from "@/lib/cn";

export type StatusTone = "neutral" | "info" | "success" | "warning" | "danger";

const toneConfig: Record<
  StatusTone,
  { container: string; icon: typeof Info }
> = {
  neutral: {
    container: "bg-surface-subtle text-muted border-line",
    icon: Clock,
  },
  info: {
    container: "bg-teal-soft text-teal-hover border-teal/20",
    icon: Info,
  },
  success: {
    container: "bg-success-soft text-success border-success/20",
    icon: CheckCircle2,
  },
  warning: {
    container: "bg-warning-soft text-warning border-warning/25",
    icon: AlertTriangle,
  },
  danger: {
    container: "bg-danger-soft text-danger border-danger/20",
    icon: AlertCircle,
  },
};

export function StatusIndicator({
  tone = "neutral",
  label,
  className,
}: {
  tone?: StatusTone;
  label: string;
  className?: string;
}) {
  const { container, icon: Icon } = toneConfig[tone];
  return (
    <span
      role="status"
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium",
        container,
        className,
      )}
    >
      <Icon className="size-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
