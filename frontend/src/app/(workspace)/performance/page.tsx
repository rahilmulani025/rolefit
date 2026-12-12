import { BarChart3 } from "lucide-react";
import { ModuleUnavailable } from "@/components/module-unavailable";

export default function PerformancePage() {
  return (
    <ModuleUnavailable
      eyebrow="Preparation"
      title="Performance"
      description="Track resume versions, role fit trends, and mock interview scores over time."
      milestoneLabel="Milestone 9"
      icon={<BarChart3 className="size-5" />}
      plannedCapabilities={[
        "Historical RoleFit scores across resume revisions",
        "Interview rubric trends and focus areas",
        "Saved reports and improvement logs",
      ]}
    />
  );
}
