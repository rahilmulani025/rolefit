import { StatusIndicator, type StatusTone } from "@/components/ui/status-indicator";
import type { ProcessingStatus } from "@/services/resumes";

const STATUS_MAP: Record<ProcessingStatus, { tone: StatusTone; label: string }> = {
  uploaded: { tone: "info", label: "Uploaded" },
  processing: { tone: "info", label: "Processing" },
  completed: { tone: "success", label: "Processed" },
  completed_with_warnings: { tone: "warning", label: "Processed with warnings" },
  failed: { tone: "danger", label: "Failed" },
};

export function ResumeStatusBadge({
  status,
  className,
}: {
  status: ProcessingStatus;
  className?: string;
}) {
  const { tone, label } = STATUS_MAP[status];
  return <StatusIndicator tone={tone} label={label} className={className} />;
}
