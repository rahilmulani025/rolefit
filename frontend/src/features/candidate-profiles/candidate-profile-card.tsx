"use client";

import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  Loader2,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { StatusIndicator, type StatusTone } from "@/components/ui/status-indicator";
import { ApiError } from "@/lib/api-client";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  acceptPendingRegeneration,
  formatCandidateProfileError,
  generateCandidateProfile,
  getAICapabilities,
  getCandidateProfileForResume,
  regenerateCandidateProfile,
  type AICapabilityStatus,
  type CandidateProfile,
  type ReviewStatus,
} from "@/services/candidate-profiles";

const REVIEW_STATUS_META: Record<ReviewStatus, { tone: StatusTone; label: string }> = {
  needs_review: { tone: "warning", label: "Needs review" },
  corrected: { tone: "info", label: "User corrected" },
  confirmed: { tone: "success", label: "Confirmed" },
};

export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  const { tone, label } = REVIEW_STATUS_META[status];
  return <StatusIndicator tone={tone} label={label} />;
}

export function CandidateProfileCard({
  resumeId,
  usableForAI,
}: {
  resumeId: string;
  usableForAI: boolean;
}) {
  const [capabilities, setCapabilities] = useState<AICapabilityStatus | null>(null);
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [consentChecked, setConsentChecked] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [acceptingRegen, setAcceptingRegen] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          getAICapabilities(token, controller.signal),
          getCandidateProfileForResume(token, resumeId, controller.signal).catch((err: unknown) => {
            if (err instanceof ApiError && err.status === 404) return null;
            throw err;
          }),
        ]),
      )
      .then(([caps, existingProfile]) => {
        if (controller.signal.aborted) return;
        setCapabilities(caps);
        setProfile(existingProfile);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setLoadError(formatCandidateProfileError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingInitial(false);
      });
    return () => controller.abort();
  }, [resumeId]);

  async function handleGenerate(isRegenerate: boolean) {
    if (generating || !consentChecked || !usableForAI) return;
    setActionError(null);
    setGenerating(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const token = await getClientAccessToken();
      const next =
        isRegenerate && profile
          ? await regenerateCandidateProfile(
              token,
              profile.id,
              { consentExternalAi: true },
              controller.signal,
            )
          : await generateCandidateProfile(
              token,
              resumeId,
              { consentExternalAi: true },
              controller.signal,
            );
      setProfile(next);
    } catch (error) {
      setActionError(formatCandidateProfileError(error));
    } finally {
      abortRef.current = null;
      setGenerating(false);
    }
  }

  async function handleAcceptRegeneration() {
    if (!profile || acceptingRegen) return;
    setAcceptingRegen(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await acceptPendingRegeneration(token, profile.id);
      setProfile(updated);
    } catch (error) {
      setActionError(formatCandidateProfileError(error));
    } finally {
      setAcceptingRegen(false);
    }
  }

  const providerLabel = capabilities?.primary_provider
    ? capabilities.primary_provider.charAt(0).toUpperCase() +
      capabilities.primary_provider.slice(1)
    : "configured AI provider";

  return (
    <Card className="border-t-4 border-t-navy">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle>AI Candidate Profile</CardTitle>
              {profile && <ReviewStatusBadge status={profile.review_status} />}
            </div>
            <CardDescription className="mt-1">
              Convert extracted resume sections into a structured, evidence-grounded profile that
              you can review and edit before job analysis.
            </CardDescription>
          </div>
          {profile && (
            <div className="flex flex-wrap items-center gap-2">
              <Link
                href={`/interviews/new?profileId=${encodeURIComponent(profile.id)}`}
                className={buttonClassName({ variant: "outline", size: "sm" })}
              >
                <span>Start Mock Interview</span>
              </Link>
              <Link
                href={`/resumes/${resumeId}/profile`}
                className={buttonClassName({ variant: "primary", size: "sm" })}
              >
                <span>Review & Edit Profile</span>
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </div>
          )}
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {loadingInitial ? (
          <div className="flex items-center gap-2.5 text-sm text-muted">
            <Loader2 className="size-4 animate-spin text-teal" aria-hidden="true" />
            <span>Checking candidate profile status…</span>
          </div>
        ) : loadError ? (
          <ErrorState title="Could not check candidate profile" description={loadError} />
        ) : (
          <>
            {!usableForAI && (
              <ErrorState
                tone="warning"
                title="Resume text required for AI extraction"
                description="No usable text was extracted from this document. Upload a text-based PDF or DOCX resume to generate a candidate profile."
              />
            )}

            {capabilities && !capabilities.available && (
              <ErrorState
                tone="warning"
                title="AI profile generation is not configured"
                description="No external AI provider key is configured on the server. Deterministic resume extraction remains available above."
              />
            )}

            {profile && (
              <div className="space-y-4 rounded-xl border border-line bg-canvas/60 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3 text-xs text-muted">
                  <span>
                    Extracted from resume using{" "}
                    <strong className="font-semibold text-navy">
                      {profile.provider} ({profile.model})
                    </strong>{" "}
                    · Prompt {profile.prompt_version}
                  </span>
                  <Badge tone="neutral">Schema v{profile.schema_version}</Badge>
                </div>

                {profile.profile_data.professional_summary && (
                  <p className="text-sm leading-relaxed text-ink">
                    {profile.profile_data.professional_summary}
                  </p>
                )}

                <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                  <div>
                    <dt className="text-xs text-muted">Skills</dt>
                    <dd className="text-base font-semibold text-navy">
                      {profile.profile_data.technical_skills.length}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Experience</dt>
                    <dd className="text-base font-semibold text-navy">
                      {profile.profile_data.work_experience.length +
                        profile.profile_data.internships.length}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Education</dt>
                    <dd className="text-base font-semibold text-navy">
                      {profile.profile_data.education.length}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Projects</dt>
                    <dd className="text-base font-semibold text-navy">
                      {profile.profile_data.projects.length}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Certifications</dt>
                    <dd className="text-base font-semibold text-navy">
                      {profile.profile_data.certifications.length}
                    </dd>
                  </div>
                </dl>

                {profile.profile_data.warnings.length > 0 && (
                  <div className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning-soft/50 px-3 py-2 text-xs text-ink">
                    <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
                    <span>
                      {profile.profile_data.warnings.length} grounding{" "}
                      {profile.profile_data.warnings.length === 1 ? "notice" : "notices"} flagged
                      for review. Open{" "}
                      <Link
                        href={`/resumes/${resumeId}/profile`}
                        className="font-semibold text-navy underline"
                      >
                        Review & Edit Profile
                      </Link>{" "}
                      to inspect.
                    </span>
                  </div>
                )}

                {profile.pending_ai_profile_data && (
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-teal/30 bg-teal-soft/50 px-3.5 py-2.5 text-xs text-ink">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="size-4 shrink-0 text-teal" aria-hidden="true" />
                      <span>
                        A newly regenerated AI draft is ready. Your reviewed profile is preserved
                        until you accept it.
                      </span>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={acceptingRegen}
                      onClick={() => void handleAcceptRegeneration()}
                    >
                      Accept new AI draft
                    </Button>
                  </div>
                )}
              </div>
            )}

            {/* Explicit consent & generation trigger */}
            {usableForAI && capabilities?.available && (
              <div className="space-y-3 rounded-xl border border-line bg-surface p-4">
                <div className="flex items-start gap-2.5 text-xs leading-relaxed text-muted">
                  <ShieldCheck className="mt-0.5 size-4 shrink-0 text-teal" aria-hidden="true" />
                  <p>
                    <strong className="font-semibold text-ink">External AI disclosure:</strong>{" "}
                    Generating a candidate profile sends your normalized resume sections (with
                    contact email and phone redacted) to{" "}
                    <strong className="font-semibold text-ink">{providerLabel}</strong>. RoleFit
                    validates all extracted claims against your source resume and never modifies
                    your original file.
                  </p>
                </div>

                <label className="flex cursor-pointer items-start gap-2.5 text-xs text-ink">
                  <input
                    type="checkbox"
                    checked={consentChecked}
                    disabled={generating}
                    onChange={(e) => setConsentChecked(e.target.checked)}
                    className="mt-0.5 size-4 accent-navy"
                  />
                  <span>
                    I confirm that my extracted resume text may be processed by {providerLabel} to
                    generate a structured candidate profile.
                  </span>
                </label>

                {generating && (
                  <div
                    role="status"
                    aria-live="polite"
                    className="flex items-center gap-2.5 rounded-lg border border-teal/25 bg-teal-soft/50 px-3.5 py-2.5 text-xs font-medium text-navy"
                  >
                    <Loader2 className="size-4 shrink-0 animate-spin text-teal" aria-hidden="true" />
                    <span>Generating and grounding candidate profile…</span>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2.5">
                  {generating ? (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => abortRef.current?.abort()}
                      leftIcon={<X className="size-4" />}
                    >
                      Cancel
                    </Button>
                  ) : (
                    <Button
                      variant={profile ? "outline" : "secondary"}
                      size="sm"
                      disabled={!consentChecked}
                      onClick={() => void handleGenerate(Boolean(profile))}
                      leftIcon={
                        profile ? (
                          <RefreshCw className="size-4" />
                        ) : (
                          <FileCheck2 className="size-4" />
                        )
                      }
                    >
                      {profile ? "Regenerate AI Profile" : "Generate AI Profile"}
                    </Button>
                  )}
                </div>
              </div>
            )}

            {actionError && (
              <ErrorState title="Candidate profile generation failed" description={actionError} />
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
