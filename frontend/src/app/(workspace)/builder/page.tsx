import { Layers } from "lucide-react";
import { ModuleUnavailable } from "@/components/module-unavailable";

export default function ResumeBuilderPage() {
  return (
    <ModuleUnavailable
      eyebrow="Preparation"
      title="Resume Builder"
      description="Review evidence-linked suggestions and export ATS-friendly PDF or DOCX versions."
      milestoneLabel="Milestone 6 & 7"
      icon={<Layers className="size-5" />}
      plannedCapabilities={[
        "Side-by-side comparison of original resume bullets and suggested edits",
        "Explicit candidate review and approval before any change is applied",
        "ATS-friendly PDF and DOCX export grounded in approved versions",
      ]}
    />
  );
}
