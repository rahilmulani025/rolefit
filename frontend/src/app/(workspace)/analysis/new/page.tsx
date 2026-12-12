"use client";

import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  FileText,
  HelpCircle,
  Loader2,
  Plus,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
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
import { createAnalysis, formatAnalysisError } from "@/services/analyses";
import {
  getAICapabilities,
  getCandidateProfileForResume,
  type AICapabilityStatus,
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
  { id: "resume", label: "Resume & profile", description: "Select confirmed" },
  { id: "role", label: "Target role", description: "Title & company" },
  { id: "jd", label: "Job description", description: "Paste posting" },
  { id: "review", label: "Review & analyze", description: "Consent & run" },
];

function NewAnalysisContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialResumeId = searchParams.get("resumeId") ?? "";

  const [stepIndex, setStepIndex] = useState(0);

  // Persisted resumes & profile state
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loadingResumes, setLoadingResumes] = useState(true);
  const [resumesLoadError, setResumesLoadError] = useState<string | null>(null);
  const [selectedResumeId, setSelectedResumeId] = useState<string>(initialResumeId);
  const [selectedProfile, setSelectedProfile] = useState<CandidateProfile | null>(null);
  const [capabilities, setCapabilities] = useState<AICapabilityStatus | null>(null);
  const [showInlineUpload, setShowInlineUpload] = useState(false);
  const [validatingResume, setValidatingResume] = useState(false);

  // Form state preserved across all steps
  const [targetRole, setTargetRole] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [location, setLocation] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [consentExternalAi, setConsentExternalAi] = useState(false);

  // Validation & submission state
  const [stepError, setStepError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const loadPersistedResumes = useCallback(async () => {
    setLoadingResumes(true);
    setResumesLoadError(null);
    try {
      const token = await getClientAccessToken();
      const [data, caps] = await Promise.all([
        listResumes(token, { limit: 50, offset: 0 }),
        getAICapabilities(token),
      ]);
      setResumes(data.items);
      setCapabilities(caps);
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
      .then((token) =>
        Promise.all([
          listResumes(token, { limit: 50, offset: 0 }, controller.signal),
          getAICapabilities(token, controller.signal),
        ]),
      )
      .then(([data, caps]) => {
        if (controller.signal.aborted) return;
        setResumes(data.items);
        setCapabilities(caps);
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

  // Fetch candidate profile status whenever selectedResumeId changes
  useEffect(() => {
    if (!selectedResumeId) return;
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) =>
        getCandidateProfileForResume(token, selectedResumeId, controller.signal).catch(
          (err: unknown) => {
            if (err instanceof ApiError && err.status === 404) return null;
            return null;
          },
        ),
      )
      .then((profile) => {
        if (!controller.signal.aborted) setSelectedProfile(profile);
      });
    return () => controller.abort();
  }, [selectedResumeId]);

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
          throw err;
        }),
      ]);
      setResumes((prev) =>
        prev.some((r) => r.id === freshResume.id)
          ? prev.map((r) => (r.id === freshResume.id ? freshResume : r))
          : [freshResume, ...prev],
      );
      setSelectedProfile(candidateProfile);

      if (!isResumeSelectable(freshResume)) {
        setStepError("This resume is not processed yet and cannot be used for analysis.");
        return false;
      }
      if (!isExtractionUsableForAnalysis(extraction)) {
        setStepError(
          "No usable text was extracted from this resume. Upload a text-based PDF or DOCX resume.",
        );
        return false;
      }
      if (!candidateProfile) {
        setStepError(
          "Generate and confirm an AI candidate profile on the resume details page before running analysis.",
        );
        return false;
      }
      if (candidateProfile.review_status !== "confirmed") {
        setStepError(
          "Review and confirm your candidate profile before running job analysis.",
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
      if (targetRole.trim().length < 2) {
        setStepError("Enter the target job role title (at least 2 characters).");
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
      if (trimmed.length > 32_000) {
        setStepError("Job description exceeds the 32,000 character limit.");
        return;
      }
    }

    setSubmitError(null);
    setStepIndex((prev) => Math.min(prev + 1, workflowSteps.length - 1));
  }

  function handleBack() {
    setStepError(null);
    setSubmitError(null);
    setStepIndex((prev) => Math.max(prev - 1, 0));
  }

  async function handleRunAnalysis() {
    if (isSubmitting || !selectedResumeId || !consentExternalAi) return;
    setSubmitError(null);
    setIsSubmitting(true);

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const token = await getClientAccessToken();
      const created = await createAnalysis(
        token,
        {
          resume_id: selectedResumeId,
          role_title: targetRole.trim(),
          company_name: companyName.trim() || undefined,
          location: location.trim() || undefined,
          job_description: jobDescription.trim(),
          consent_external_ai: true,
        },
        controller.signal,
      );
      router.push(`/analysis/${created.id}`);
    } catch (error) {
      setSubmitError(formatAnalysisError(error));
    } finally {
      abortRef.current = null;
      setIsSubmitting(false);
    }
  }

  const providerLabel = capabilities?.primary_provider
    ? capabilities.primary_provider.charAt(0).toUpperCase() +
      capabilities.primary_provider.slice(1)
    : "configured AI provider";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Job Analysis"
        title="Analyze a new job"
        description="Select a confirmed candidate profile, enter your target role, and paste the job description."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/analysis"
              className={buttonClassName({ variant: "outline", size: "sm" })}
            >
              Analysis history
            </Link>
            <Dialog>
              <DialogTrigger asChild>
                <Button variant="ghost" size="sm" leftIcon={<Eye className="size-4" />}>
                  Sample output
                </Button>
              </DialogTrigger>
              <DialogContent className="max-h-[85dvh] max-w-3xl overflow-y-auto">
                <DialogHeader>
                  <DialogTitle>Sample RoleFit Analysis Output</DialogTitle>
                  <DialogDescription>
                    Illustrative example data showing the alignment breakdown format.
                  </DialogDescription>
                </DialogHeader>
                <div className="mt-4">
                  <AnalysisResultView analysis={ILLUSTRATIVE_SAMPLE_ANALYSIS} isSample />
                </div>
              </DialogContent>
            </Dialog>
          </div>
        }
      />

      <StepIndicator
        steps={workflowSteps}
        currentStepIndex={stepIndex}
        onStepSelect={(targetIdx) => {
          if (targetIdx <= stepIndex && !isSubmitting) {
            setStepError(null);
            setSubmitError(null);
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
                  <CardTitle>Step 1: Choose a resume with a confirmed profile</CardTitle>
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
                      RoleFit matches job requirements against your confirmed candidate profile.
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
                Select one of your processed resumes below. Only resumes with a confirmed
                candidate profile can be analyzed.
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
                      setSelectedProfile(null);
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
                  description="Upload a PDF or DOCX resume to generate your candidate profile and run job analysis."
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
                              setSelectedProfile(null);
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
                              {isSelected &&
                                (selectedProfile ? (
                                  <ReviewStatusBadge status={selectedProfile.review_status} />
                                ) : (
                                  <Badge tone="warning">Profile needed</Badge>
                                ))}
                            </div>
                            <p className="mt-0.5 truncate text-xs text-muted">
                              {resume.original_filename} · {formatResumeFileSize(resume.file_size)}
                            </p>
                          </div>
                        </div>

                        <Link
                          href={
                            isSelected && selectedProfile
                              ? `/resumes/${resume.id}/profile`
                              : `/resumes/${resume.id}`
                          }
                          className="shrink-0 self-end text-xs font-medium text-navy hover:underline sm:self-center"
                        >
                          {isSelected && selectedProfile
                            ? "Review profile →"
                            : "Open details →"}
                        </Link>
                      </label>
                    );
                  })}
                </fieldset>
              )}

              {selectedResume && (!selectedProfile || selectedProfile.review_status !== "confirmed") && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning-soft/50 px-4 py-3 text-xs text-ink">
                  <span>
                    {!selectedProfile
                      ? "Generate and confirm a candidate profile for this resume before running analysis."
                      : "Your candidate profile is not confirmed yet. Review and confirm it to continue."}
                  </span>
                  <Link
                    href={
                      selectedProfile
                        ? `/resumes/${selectedResume.id}/profile`
                        : `/resumes/${selectedResume.id}`
                    }
                    className="font-semibold text-navy underline underline-offset-4 hover:no-underline"
                  >
                    {selectedProfile ? "Confirm profile →" : "Generate profile →"}
                  </Link>
                </div>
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
                Tell us the exact title from the job posting so we can frame requirements
                accurately.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Input
                label="Target job role"
                placeholder="e.g., Junior Backend Engineer, Data Analyst Intern"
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
                  hint="Optional. Helps label your analysis in history."
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                />
                <Input
                  label="Location (optional)"
                  placeholder="e.g., Remote, Bangalore"
                  hint="Optional."
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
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
                rows={9}
                placeholder="Paste the full job posting here, including responsibilities and qualifications..."
                hint="40–32,000 characters. Including required and preferred qualifications gives the clearest gap breakdown."
                value={jobDescription}
                characterCount={jobDescription.length}
                maxCharacters={32_000}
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
              <CardTitle>Step 4: Review and run analysis</CardTitle>
              <CardDescription>
                Confirm your inputs and authorize AI requirement extraction. RoleFit calculates all
                scores deterministically in Python.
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
                      {selectedProfile && <ReviewStatusBadge status={selectedProfile.review_status} />}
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
                      {companyName.trim() ? companyName : "Company not specified"}
                      {location.trim() ? ` · ${location}` : ""}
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

              <div className="space-y-3 rounded-xl border border-line bg-surface p-4">
                <div className="flex items-start gap-2.5 text-xs leading-relaxed text-muted">
                  <ShieldCheck className="mt-0.5 size-4 shrink-0 text-teal" aria-hidden="true" />
                  <p>
                    <strong className="font-semibold text-ink">External AI disclosure:</strong>{" "}
                    Running this analysis sends the job description and your minimized confirmed
                    candidate profile (no contact email or phone) to{" "}
                    <strong className="font-semibold text-ink">{providerLabel}</strong> to extract
                    requirements and resolve ambiguous matches. All RoleFit scores are computed
                    deterministically by Python.
                  </p>
                </div>

                <label className="flex cursor-pointer items-start gap-2.5 text-xs text-ink">
                  <input
                    type="checkbox"
                    checked={consentExternalAi}
                    disabled={isSubmitting}
                    onChange={(e) => setConsentExternalAi(e.target.checked)}
                    className="mt-0.5 size-4 accent-navy"
                  />
                  <span>
                    I confirm that the job description and my confirmed profile summary may be
                    processed by {providerLabel} for this analysis.
                  </span>
                </label>
              </div>

              {isSubmitting && (
                <div
                  role="status"
                  aria-live="polite"
                  className="flex items-center gap-2.5 rounded-lg border border-teal/25 bg-teal-soft/50 px-4 py-3 text-xs font-medium text-navy"
                >
                  <Loader2 className="size-4 shrink-0 animate-spin text-teal" aria-hidden="true" />
                  <span>
                    Extracting job requirements, validating evidence, and computing RoleFit Score…
                  </span>
                </div>
              )}

              {submitError && (
                <ErrorState title="Could not complete analysis" description={submitError} />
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
          ) : isSubmitting ? (
            <Button
              variant="outline"
              size="md"
              onClick={() => abortRef.current?.abort()}
              leftIcon={<X className="size-4" />}
            >
              Cancel analysis
            </Button>
          ) : (
            <Button
              variant="secondary"
              size="md"
              disabled={!consentExternalAi}
              onClick={() => void handleRunAnalysis()}
              leftIcon={<CheckCircle2 className="size-4" />}
            >
              Analyze resume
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
