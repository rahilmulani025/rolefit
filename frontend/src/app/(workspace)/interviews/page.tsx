import { MessageSquareText } from "lucide-react";
import { ModuleUnavailable } from "@/components/module-unavailable";

export default function MockInterviewsPage() {
  return (
    <ModuleUnavailable
      eyebrow="Preparation"
      title="Mock Interviews"
      description="Practice role-specific technical and behavioral questions tailored to your target job."
      milestoneLabel="Milestone 8 & 9"
      icon={<MessageSquareText className="size-5" />}
      plannedCapabilities={[
        "Questions generated from your target role requirements and identified gaps",
        "Structured answer submission and rubric-based evaluation",
        "Actionable feedback tied to your actual experience",
      ]}
    />
  );
}
