import { AlertCircle } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export function ErrorState({
  title,
  description,
  action,
  tone = "danger",
  className,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  tone?: "danger" | "warning" | "info";
  className?: string;
}) {
  const styles = {
    danger: "border-danger/25 bg-danger-soft/60 text-danger",
    warning: "border-warning/30 bg-warning-soft/70 text-warning",
    info: "border-teal/25 bg-teal-soft/60 text-teal-hover",
  };

  return (
    <div
      role="alert"
      className={cn("rounded-xl border p-4 sm:p-5", styles[tone], className)}
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-ink">{title}</h3>
          <p className="mt-1 text-sm leading-relaxed text-muted">{description}</p>
          {action && <div className="mt-3">{action}</div>}
        </div>
      </div>
    </div>
  );
}
