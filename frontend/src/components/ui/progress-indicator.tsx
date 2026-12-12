import { Check } from "lucide-react";
import { cn } from "@/lib/cn";

export function ProgressBar({
  value,
  max = 100,
  label,
  tone = "teal",
  showValue = false,
  className,
}: {
  value: number;
  max?: number;
  label: string;
  tone?: "teal" | "navy" | "success" | "warning";
  showValue?: boolean;
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(value, max));
  const percent = max > 0 ? Math.round((clamped / max) * 100) : 0;

  const barColors = {
    teal: "bg-teal",
    navy: "bg-navy",
    success: "bg-success",
    warning: "bg-warning",
  };

  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-ink">{label}</span>
        {showValue && <span className="font-semibold text-navy">{percent}%</span>}
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={clamped}
        className="h-2 w-full overflow-hidden rounded-full bg-surface-subtle"
      >
        <div
          className={cn("h-full rounded-full transition-all", barColors[tone])}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}

export type StepItem = {
  id: string;
  label: string;
  description?: string;
};

export function StepIndicator({
  steps,
  currentStepIndex,
  onStepSelect,
  className,
}: {
  steps: StepItem[];
  currentStepIndex: number;
  onStepSelect?: (index: number) => void;
  className?: string;
}) {
  return (
    <nav aria-label="Progress" className={cn("w-full", className)}>
      <ol className="grid grid-cols-1 gap-2 sm:grid-cols-4 sm:gap-3">
        {steps.map((step, index) => {
          const isCompleted = index < currentStepIndex;
          const isCurrent = index === currentStepIndex;
          const isClickable = Boolean(onStepSelect && index <= currentStepIndex);

          const inner = (
            <div
              className={cn(
                "flex items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors",
                isCurrent
                  ? "border-navy bg-navy/5 text-navy"
                  : isCompleted
                    ? "border-teal/30 bg-teal-soft/50 text-ink"
                    : "border-line bg-surface text-muted",
              )}
            >
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold",
                  isCurrent
                    ? "bg-navy text-white"
                    : isCompleted
                      ? "bg-teal text-white"
                      : "bg-surface-subtle text-muted",
                )}
              >
                {isCompleted ? <Check className="size-3.5" aria-hidden="true" /> : index + 1}
              </span>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold">{step.label}</p>
                {step.description && (
                  <p className="truncate text-[11px] text-muted">{step.description}</p>
                )}
              </div>
            </div>
          );

          return (
            <li key={step.id} aria-current={isCurrent ? "step" : undefined}>
              {isClickable && onStepSelect ? (
                <button
                  type="button"
                  onClick={() => onStepSelect(index)}
                  className="w-full cursor-pointer rounded-lg text-left"
                >
                  {inner}
                </button>
              ) : (
                inner
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
