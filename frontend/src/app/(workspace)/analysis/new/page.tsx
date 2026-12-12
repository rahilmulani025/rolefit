"use client";

import { ArrowLeft, ArrowRight, CheckCircle2, Eye, HelpCircle } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ErrorState } from "@/components/ui/error-state";
import { FileUpload, type SelectedResumeFile } from "@/components/ui/file-upload";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StepIndicator, type StepItem } from "@/components/ui/progress-indicator";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { AnalysisResultView } from "@/features/analysis/analysis-result-view";
import { ILLUSTRATIVE_SAMPLE_ANALYSIS } from "@/features/analysis/sample-analysis";

const workflowSteps: StepItem[] = [
  { id: "resume", label: "Resume", description: "Choose or upload" },
  { id: "role", label: "Target role", description: "Title & company" },
  { id: "jd", label: "Job description", description: "Paste posting" },
  { id: "review", label: "Review", description: "Confirm details" },
];

const experienceOptions = [
  { value: "student", label: "Student / Internship seeker" },
  { value: "graduate", label: "Fresh graduate / Entry-level" },
  { value: "early", label: "Early career (1–3 years)" },
  { value: "experienced", label: "Mid-level or senior" },
];

export default function NewAnalysisPage() {
  const [stepIndex, setStepIndex] = useState(0);

  // Form state preserved across all steps
  const [selectedResume, setSelectedResume] = useState<SelectedResumeFile | null>(null);
  const [targetRole, setTargetRole] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("graduate");
  const [jobDescription, setJobDescription] = useState("");

  // Validation & submission state
  const [stepError, setStepError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [integrationPendingNotice, setIntegrationPendingNotice] = useState(false);

  function validateCurrentStep(): boolean {
    setStepError(null);

    if (stepIndex === 0) {
      if (!selectedResume) {
        setStepError("Please select a PDF or DOCX resume to continue.");
        return false;
      }
      return true;
    }

    if (stepIndex === 1) {
      if (!targetRole.trim()) {
        setStepError("Enter the target job role title (for example, Junior Software Engineer).");
        return false;
      }
      return true;
    }

    if (stepIndex === 2) {
      const trimmed = jobDescription.trim();
      if (!trimmed) {
        setStepError("Paste the job description text to continue.");
        return false;
      }
      if (trimmed.length < 40) {
        setStepError(
          "Please paste a fuller job description (at least 40 characters) so requirements can be evaluated.",
        );
        return false;
      }
      return true;
    }

    return true;
  }

  function handleNext() {
    if (!validateCurrentStep()) return;
    setIntegrationPendingNotice(false);
    setStepIndex((prev) => Math.min(prev + 1, workflowSteps.length - 1));
  }

  function handleBack() {
    setStepError(null);
    setIntegrationPendingNotice(false);
    setStepIndex((prev) => Math.max(prev - 1, 0));
  }

  function handleRunAnalysis() {
    setIsSubmitting(true);
    setIntegrationPendingNotice(false);
    window.setTimeout(() => {
      setIsSubmitting(false);
      setIntegrationPendingNotice(true);
    }, 350);
  }

  return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Job Analysis"
          title="Analyze a new job"
          description="Follow four quick steps to prepare your resume and target job description for RoleFit evaluation."
          actions={
            <Dialog>
              <DialogTrigger asChild>
                <Button variant="outline" size="sm" leftIcon={<Eye className="size-4" />}>
                  Preview sample output
                </Button>
              </DialogTrigger>
              <DialogContent className="max-h-[85dvh] max-w-3xl overflow-y-auto">
                <DialogHeader>
                  <DialogTitle>Sample RoleFit Analysis Output</DialogTitle>
                  <DialogDescription>
                    Illustrative example showing the future results layout. Real analysis scores
                    will be generated once Milestones 3–5 are connected.
                  </DialogDescription>
                </DialogHeader>
                <div className="mt-4">
                  <AnalysisResultView analysis={ILLUSTRATIVE_SAMPLE_ANALYSIS} isSample />
                </div>
              </DialogContent>
            </Dialog>
          }
        />

        <StepIndicator
          steps={workflowSteps}
          currentStepIndex={stepIndex}
          onStepSelect={(targetIdx) => {
            if (targetIdx <= stepIndex) {
              setStepError(null);
              setIntegrationPendingNotice(false);
              setStepIndex(targetIdx);
            }
          }}
        />

        <Card>
          {stepIndex === 0 && (
            <>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <CardTitle>Step 1: Choose or upload a resume</CardTitle>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button
                        type="button"
                        aria-label="Resume format help"
                        className="inline-flex size-6 cursor-pointer items-center justify-center rounded-full text-muted hover:bg-surface-subtle hover:text-navy"
                      >
                        <HelpCircle className="size-4" aria-hidden="true" />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent>
                      Choose the resume you plan to submit. PDF and DOCX files are supported up to 5
                      MB.
                    </TooltipContent>
                  </Tooltip>
                </div>
                <CardDescription>
                  No saved resumes are stored yet in Milestone 1. Select a local PDF or DOCX file
                  below to continue.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <FileUpload
                  selectedFile={selectedResume}
                  onFileSelect={(file) => {
                    setSelectedResume(file);
                    setStepError(null);
                  }}
                  onFileRemove={() => setSelectedResume(null)}
                  error={stepError ?? undefined}
                />
              </CardContent>
            </>
          )}

          {stepIndex === 1 && (
            <>
              <CardHeader>
                <CardTitle>Step 2: Enter target job role</CardTitle>
                <CardDescription>
                  Tell us the exact title from the job posting so we can frame expectations
                  accurately.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <Input
                  label="Target job role"
                  placeholder="e.g., Junior Frontend Developer, Data Analyst Intern"
                  hint="Use the role title shown on the job listing."
                  value={targetRole}
                  onChange={(e) => {
                    setTargetRole(e.target.value);
                    if (stepError) setStepError(null);
                  }}
                  error={stepError ?? undefined}
                  required
                />

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Input
                    label="Company name (optional)"
                    placeholder="e.g., Acme Corp"
                    hint="Optional. Helps label your analysis in your workspace."
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                  />
                  <Select
                    label="Career stage"
                    options={experienceOptions}
                    value={experienceLevel}
                    onValueChange={setExperienceLevel}
                    hint="Helps tailor guidance for students or recent graduates."
                  />
                </div>
              </CardContent>
            </>
          )}

          {stepIndex === 2 && (
            <>
              <CardHeader>
                <CardTitle>Step 3: Paste job description</CardTitle>
                <CardDescription>
                  Copy the responsibilities, required skills, and preferred qualifications from the
                  job posting.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <Textarea
                  label="Job description"
                  rows={8}
                  placeholder="Paste the full job posting here, including responsibilities and qualifications..."
                  hint="Tip: Including both required and preferred qualifications gives the clearest gap breakdown."
                  value={jobDescription}
                  characterCount={jobDescription.length}
                  onChange={(e) => {
                    setJobDescription(e.target.value);
                    if (stepError) setStepError(null);
                  }}
                  error={stepError ?? undefined}
                  required
                />
              </CardContent>
            </>
          )}

          {stepIndex === 3 && (
            <>
              <CardHeader>
                <CardTitle>Step 4: Review details</CardTitle>
                <CardDescription>
                  Confirm your inputs before submitting. You can go back to any step without losing
                  your text.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="divide-y divide-line rounded-xl border border-line bg-canvas/60">
                  <div className="flex flex-wrap items-center justify-between gap-2 p-4">
                    <div>
                      <p className="text-xs font-medium text-muted">Resume document</p>
                      <div className="mt-1 flex items-center gap-2">
                        <p className="text-sm font-semibold text-navy">
                          {selectedResume?.name ?? "None selected"}
                        </p>
                        {selectedResume && <Badge tone="teal">{selectedResume.extension}</Badge>}
                      </div>
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => setStepIndex(0)}>
                      Edit
                    </Button>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 p-4">
                    <div>
                      <p className="text-xs font-medium text-muted">Target role</p>
                      <p className="mt-1 text-sm font-semibold text-navy">{targetRole}</p>
                      <p className="text-xs text-muted">
                        {companyName.trim() ? companyName : "Company not specified"} ·{" "}
                        {experienceOptions.find((opt) => opt.value === experienceLevel)?.label}
                      </p>
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => setStepIndex(1)}>
                      Edit
                    </Button>
                  </div>

                  <div className="flex flex-wrap items-start justify-between gap-2 p-4">
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium text-muted">Job description</p>
                      <p className="mt-1 line-clamp-3 text-sm leading-relaxed text-ink">
                        {jobDescription}
                      </p>
                      <p className="mt-1 text-xs text-muted">
                        {jobDescription.trim().length.toLocaleString()} characters
                      </p>
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => setStepIndex(2)}>
                      Edit
                    </Button>
                  </div>
                </div>

                {integrationPendingNotice && (
                  <ErrorState
                    tone="warning"
                    title="Backend analysis integration pending (Milestones 3–5)"
                    description="Your inputs are ready, but real resume parsing and RoleFit scoring are not connected yet. Milestone 1 does not generate simulated scores."
                  />
                )}
              </CardContent>
            </>
          )}

          <CardFooter className="justify-between">
            <Button
              variant="outline"
              size="md"
              onClick={handleBack}
              disabled={stepIndex === 0 || isSubmitting}
              leftIcon={<ArrowLeft className="size-4" />}
            >
              Back
            </Button>

            {stepIndex < workflowSteps.length - 1 ? (
              <Button
                variant="primary"
                size="md"
                onClick={handleNext}
                rightIcon={<ArrowRight className="size-4" />}
              >
                Continue
              </Button>
            ) : (
              <Button
                variant="secondary"
                size="md"
                loading={isSubmitting}
                onClick={handleRunAnalysis}
                leftIcon={<CheckCircle2 className="size-4" />}
              >
                Run RoleFit analysis
              </Button>
            )}
          </CardFooter>
        </Card>
      </div>
  );
}
