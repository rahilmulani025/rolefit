"use client";

import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  FileText,
  HelpCircle,
  Plus,
} from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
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
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StepIndicator, type StepItem } from "@/components/ui/progress-indicator";
import { Select } from "@/components/ui/select";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { AnalysisResultView } from "@/features/analysis/analysis-result-view";
import { ILLUSTRATIVE_SAMPLE_ANALYSIS } from "@/features/analysis/sample-analysis";
import { ReviewStatusBadge } from "@/features/candidate-profiles/candidate-profile-card";
import { ResumeStatusBadge } from "@/features/resumes/resume-status-badge";
import { ResumeUploadPanel } from "@/features/resumes/resume-upload-panel";
import { ApiError } from "@/lib/api-client";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  getCandidateProfileForResume,
  type CandidateProfile,
} from "@/services/candidate-profiles";
import {
  formatResumeError,
  formatResumeExtension,
  formatResumeFileSize,
  getResume,
  getResumeExtraction,
  isExtractionUsableForAnalysis,
  isResumeSelectable,
  listResumes,
  type Resume,
} from "@/services/resumes";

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

function NewAnalysisContent() {
  const searchParams = useSearchParams();
  const initialResumeId = searchParams.get("resumeId") ?? "";

  const [stepIndex, setStepIndex] = useState(0);

  // Persisted resumes state
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loadingResumes, setLoadingResumes] = useState(true);
  const [resumesLoadError, setResumesLoadError] = useState<string | null>(null);
  const [selectedResumeId, setSelectedResumeId] = useState<string>(initialResumeId);
  const [selectedProfile, setSelectedProfile] = useState<CandidateProfile | null>(null);
  const [showInlineUpload, setShowInlineUpload] = useState(false);
  const [validatingResume, setValidatingResume] = useState(false);

  // Form state preserved across all steps
  const [targetRole, setTargetRole] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("graduate");
  const [jobDescription, setJobDescription] = useState("");

  // Validation & submission state
  const [stepError, setStepError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [integrationPendingNotice, setIntegrationPendingNotice] = useState(false);

  const loadPersistedResumes = useCallback(async () => {
    setLoadingResumes(true);
    setResumesLoadError(null);
    try {
      const token = await getClientAccessToken();
      const data = await listResumes(token, { limit: 50, offset: 0 });
      setResumes(data.items);
      if (initialResumeId && data.items.some((r) => r.id === initialResumeId)) {
        setSelectedResumeId(initialResumeId);
      }
    } catch (error) {
      setResumesLoadError(formatResumeError(error));
    } finally {
      setLoadingResumes(false);
    }
  }, [initialResumeId]);

  useEffect(() => {
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) => listResumes(token, { limit: 50, offset: 0 }, controller.signal))
      .then((data) => {
        if (controller.signal.aborted) return;
        setResumes(data.items);
        if (initialResumeId && data.items.some((r) => r.id === initialResumeId)) {
          setSelectedResumeId(initialResumeId);
        }
        setResumesLoadError(null);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setResumesLoadError(formatResumeError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingResumes(false);
      });
    return () => controller.abort();
  }, [initialResumeId]);

  const selectedResume = resumes.find((r) => r.id === selectedResumeId) ?? null;

  async function validateAndAdvanceFromStep0(): Promise<boolean> {
    if (!selectedResumeId) {
      setStepError("Select a processed resume or upload a new one to continue.");
      return false;
    }

    setValidatingResume(true);
    try {
      const token = await getClientAccessToken();
      const [freshResume, extraction, candidateProfile] = await Promise.all([
        getResume(token, selectedResumeId),
        getResumeExtraction(token, selectedResumeId),
        getCandidateProfileForResume(token, selectedResumeId).catch((err: unknown) => {
          if (err instanceof ApiError && err.status === 404) return null;
          return null;
        }),
      ]);
      setSelectedProfile(candidateProfile);
      setResumes((prev) =>
        prev.some((r) => r.id === freshResume.id)
          ? prev.map((r) => (r.id === freshResume.id ? freshResume : r))
          : [freshResume, ...prev],
      );

      if (!isResumeSelectable(freshResume)) {
        setStepError("This resume is not processed yet and cannot be used for analysis.");
        return false;
      }
      if (!isExtractionUsableForAnalysis(extraction)) {
        setStepError(
          "No usable text was extracted from this resume (for example, an image-only PDF). Upload a text-based PDF or DOCX resume.",
        );
        return false;
      }
      return true;
    } catch (error) {
      setStepError(formatResumeError(error));
      return false;
    } finally {
      setValidatingResume(false);
    }
  }

  async function handleNext() {
    setStepError(null);

    if (stepIndex === 0) {
      const ok = await validateAndAdvanceFromStep0();
      if (!ok) return;
    } else if (stepIndex === 1) {
      if (!targetRole.trim()) {
        setStepError("Enter the target job role title (for example, Junior Software Engineer).");
        return;
      }
    } else if (stepIndex === 2) {
      const trimmed = jobDescription.trim();
      if (!trimmed) {
        setStepError("Paste the job description text to continue.");
        return;
      }
      if (trimmed.length < 40) {
        setStepError(
          "Please paste a fuller job description (at least 40 characters) so requirements can be evaluated.",
        );
        return;
      }
    }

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
    }, 300);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Job Analysis"
        title="Analyze a new job"
        description="Select a processed resume, enter your target role, and paste the job description."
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
                  Illustrative example showing the future results layout. Real analysis scores will
                  be generated once Milestones 4–5 are connected.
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
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <CardTitle>Step 1: Choose or upload a resume</CardTitle>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button
                        type="button"
                        aria-label="Resume selection help"
                        className="inline-flex size-6 cursor-pointer items-center justify-center rounded-full text-muted hover:bg-surface-subtle hover:text-navy"
                      >
                        <HelpCircle className="size-4" aria-hidden="true" />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent>
                      Choose an existing processed resume or upload a new text-based PDF or DOCX.
                    </TooltipContent>
                  </Tooltip>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  leftIcon={<Plus className="size-4" />}
                  onClick={() => setShowInlineUpload((prev) => !prev)}
                >
                  {showInlineUpload ? "Hide upload" : "Upload new resume"}
                </Button>
              </div>
              <CardDescription>
                Select one of your saved resumes below or upload a new document.
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-4">
              {showInlineUpload && (
                <div className="rounded-xl border border-line bg-canvas/50 p-4">
                  <ResumeUploadPanel
                    compact
                    onUploaded={(created) => {
                      setResumes((prev) => [created, ...prev]);
                      setSelectedResumeId(created.id);
                      setShowInlineUpload(false);
                      setStepError(null);
                    }}
                  />
                </div>
              )}

              {loadingResumes ? (
                <SkeletonCard />
              ) : resumesLoadError ? (
                <ErrorState
                  title="Could not load saved resumes"
                  description={resumesLoadError}
                  action={
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void loadPersistedResumes()}
                    >
                      Try again
                    </Button>
                  }
                />
              ) : resumes.length === 0 ? (
                <EmptyState
                  icon={<FileText className="size-5" />}
                  title="No saved resumes yet"
                  description="Upload a PDF or DOCX resume to use it in your job analysis."
                  action={
                    !showInlineUpload ? (
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => setShowInlineUpload(true)}
                      >
                        Upload resume
                      </Button>
                    ) : undefined
                  }
                />
              ) : (
                <fieldset className="space-y-2.5">
                  <legend className="sr-only">Select a saved resume</legend>
                  {resumes.map((resume) => {
                    const selectable = isResumeSelectable(resume);
                    const isSelected = selectedResumeId === resume.id;
                    const ext = formatResumeExtension(
                      resume.content_type,
                      resume.original_filename,
                    );

                    return (
                      <label
                        key={resume.id}
                        className={`flex cursor-pointer flex-col justify-between gap-2 rounded-xl border p-3.5 transition-colors sm:flex-row sm:items-center ${
                          !selectable
                            ? "cursor-not-allowed border-line bg-surface-subtle/50 opacity-70"
                            : isSelected
                              ? "border-navy bg-navy/5"
                              : "border-line bg-surface hover:border-line-strong"
                        }`}
                      >
                        <div className="flex min-w-0 items-start gap-3">
                          <input
                            type="radio"
                            name="selectedResume"
                            value={resume.id}
                            checked={isSelected}
                            disabled={!selectable}
                            onChange={() => {
                              setSelectedResumeId(resume.id);
                              setStepError(null);
                            }}
                            className="mt-1 size-4 accent-navy"
                          />
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="truncate text-sm font-semibold text-navy">
                                {resume.display_name}
                              </span>
                              <Badge tone="teal">{ext}</Badge>
                              <ResumeStatusBadge status={resume.processing_status} />
                            </div>
                            <p className="mt-0.5 truncate text-xs text-muted">
                              {resume.original_filename} · {formatResumeFileSize(resume.file_size)}
                            </p>
                          </div>
                        </div>

                        <Link
                          href={`/resumes/${resume.id}`}
                          className="shrink-0 self-end text-xs font-medium text-navy hover:underline sm:self-center"
                        >
                          Review →
                        </Link>
                      </label>
                    );
                  })}
                </fieldset>
              )}

              {stepError && <ErrorState title="Cannot continue" description={stepError} />}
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
                Copy the responsibilities, required skills, and preferred qualifications from the job
                posting.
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
                    <p className="text-xs font-medium text-muted">Resume & candidate profile</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-navy">
                        {selectedResume?.display_name ?? "None selected"}
                      </p>
                      {selectedResume && (
                        <Badge tone="teal">
                          {formatResumeExtension(
                            selectedResume.content_type,
                            selectedResume.original_filename,
                          )}
                        </Badge>
                      )}
                      {selectedProfile ? (
                        <ReviewStatusBadge status={selectedProfile.review_status} />
                      ) : (
                        <Badge tone="neutral">No AI profile yet</Badge>
                      )}
                    </div>
                    {selectedResume && (
                      <Link
                        href={
                          selectedProfile
                            ? `/resumes/${selectedResume.id}/profile`
                            : `/resumes/${selectedResume.id}`
                        }
                        className="mt-1 inline-block text-xs font-medium text-teal hover:underline"
                      >
                        {selectedProfile
                          ? "Review candidate profile →"
                          : "Generate AI candidate profile →"}
                      </Link>
                    )}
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
                  title="Job analysis & scoring activate in Milestones 4–5"
                  description="Your persisted resume is selected and validated, but AI requirement parsing and RoleFit scoring are not connected yet. Milestone 3 does not generate simulated scores."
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
            disabled={stepIndex === 0 || isSubmitting || validatingResume}
            leftIcon={<ArrowLeft className="size-4" />}
          >
            Back
          </Button>

          {stepIndex < workflowSteps.length - 1 ? (
            <Button
              variant="primary"
              size="md"
              loading={validatingResume}
              onClick={() => void handleNext()}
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

export default function NewAnalysisPage() {
  return (
    <Suspense fallback={<SkeletonCard />}>
      <NewAnalysisContent />
    </Suspense>
  );
}
