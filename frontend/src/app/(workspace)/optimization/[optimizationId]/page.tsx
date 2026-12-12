"use client";

import {
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  Edit3,
  FileText,
  Info,
  Layers,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldAlert,
  X,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  compareOptimizationScores,
  formatOptimizationError,
  getOptimizationSession,
  regenerateRecommendation,
  reviewRecommendation,
  saveResumeVersion,
  type OptimizationRecommendation,
  type OptimizationSession,
  type ResumeDocumentData,
  type ScoreComparisonResponse,
} from "@/services/optimizations";

type RecFilter = "all" | "pending" | "accepted" | "rejected" | "advisory";

function validationTone(status: OptimizationRecommendation["validation_status"]): BadgeTone {
  if (status === "valid") return "success";
  if (status === "needs_clarification") return "warning";
  return "danger";
}

function validationLabel(status: OptimizationRecommendation["validation_status"]): string {
  if (status === "valid") return "Verified evidence";
  if (status === "needs_clarification") return "Needs clarification";
  return "Blocked (unsupported)";
}

function reviewTone(status: OptimizationRecommendation["review_status"]): BadgeTone {
  if (status === "accepted" || status === "edited") return "teal";
  if (status === "rejected") return "neutral";
  return "warning";
}

function DraftPreview({ doc }: { doc: ResumeDocumentData }) {
  return (
    <div className="space-y-5 text-sm">
      <div className="rounded-lg border border-line bg-canvas p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-base font-semibold text-navy">
            {doc.contact_information.full_name || "Candidate"}
          </p>
          <Badge tone="neutral">Local contact info (not sent to AI)</Badge>
        </div>
        <p className="mt-1 text-xs text-muted">
          {[doc.contact_information.email, doc.contact_information.phone]
            .filter(Boolean)
            .join(" · ") || "Contact details preserved from original extraction."}
        </p>
      </div>

      {doc.professional_summary && (
        <section className="space-y-1.5">
          <h3 className="text-xs font-semibold tracking-wide text-navy uppercase">
            Professional Summary
          </h3>
          <p className="rounded-lg border border-line bg-surface p-3 leading-relaxed text-ink">
            {doc.professional_summary}
          </p>
        </section>
      )}

      {doc.technical_skills.length > 0 && (
        <section className="space-y-1.5">
          <h3 className="text-xs font-semibold tracking-wide text-navy uppercase">
            Technical Skills
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {doc.technical_skills.map((skill) => (
              <Badge
                key={skill.id}
                tone={
                  skill.origin === "optimization_accepted" ||
                  skill.origin === "optimization_edited"
                    ? "teal"
                    : "neutral"
                }
              >
                {skill.name}
              </Badge>
            ))}
          </div>
        </section>
      )}

      {doc.work_experience.length > 0 && (
        <section className="space-y-2.5">
          <h3 className="text-xs font-semibold tracking-wide text-navy uppercase">
            Work Experience
          </h3>
          {doc.work_experience.map((exp) => (
            <div key={exp.id} className="rounded-lg border border-line bg-surface p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-navy">
                  {exp.job_title} · <span className="font-normal text-ink">{exp.organization}</span>
                </p>
                <Badge tone="neutral">{exp.origin.replace(/_/g, " ")}</Badge>
              </div>
              {(exp.start_date || exp.end_date) && (
                <p className="mt-0.5 text-xs text-muted">
                  {[exp.start_date, exp.end_date].filter(Boolean).join(" – ")}
                </p>
              )}
              {exp.description && <p className="mt-2 text-xs text-ink">{exp.description}</p>}
              {exp.responsibilities.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-ink">
                  {exp.responsibilities.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </section>
      )}

      {doc.internships.length > 0 && (
        <section className="space-y-2.5">
          <h3 className="text-xs font-semibold tracking-wide text-navy uppercase">Internships</h3>
          {doc.internships.map((exp) => (
            <div key={exp.id} className="rounded-lg border border-line bg-surface p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-navy">
                  {exp.job_title} · <span className="font-normal text-ink">{exp.organization}</span>
                </p>
                <Badge tone="neutral">{exp.origin.replace(/_/g, " ")}</Badge>
              </div>
              {exp.responsibilities.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-ink">
                  {exp.responsibilities.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </section>
      )}

      {doc.projects.length > 0 && (
        <section className="space-y-2.5">
          <h3 className="text-xs font-semibold tracking-wide text-navy uppercase">Projects</h3>
          {doc.projects.map((proj) => (
            <div key={proj.id} className="rounded-lg border border-line bg-surface p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-navy">{proj.title}</p>
                <Badge tone="neutral">{proj.origin.replace(/_/g, " ")}</Badge>
              </div>
              {proj.description && <p className="mt-1.5 text-xs text-ink">{proj.description}</p>}
              {proj.responsibilities.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-ink">
                  {proj.responsibilities.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </section>
      )}

      {doc.education.length > 0 && (
        <section className="space-y-2">
          <h3 className="text-xs font-semibold tracking-wide text-navy uppercase">Education</h3>
          {doc.education.map((edu) => (
            <div key={edu.id} className="rounded-lg border border-line bg-surface p-3">
              <p className="font-semibold text-navy">{edu.institution}</p>
              <p className="text-xs text-muted">
                {[edu.degree, edu.specialization, edu.start_date, edu.end_date]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}

export default function OptimizationDetailPage() {
  const params = useParams<{ optimizationId: string }>();
  const router = useRouter();
  const optimizationId = params?.optimizationId ?? "";

  const [session, setSession] = useState<OptimizationSession | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyRecId, setBusyRecId] = useState<string | null>(null);
  const [editingRecId, setEditingRecId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const [filter, setFilter] = useState<RecFilter>("all");
  const [activeTab, setActiveTab] = useState<"recommendations" | "draft">("recommendations");

  const [comparing, setComparing] = useState(false);
  const [comparison, setComparison] = useState<ScoreComparisonResponse | null>(null);

  const [saveOpen, setSaveOpen] = useState(false);
  const [versionName, setVersionName] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedVersionId, setSavedVersionId] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    if (!optimizationId) return;
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const data = await getOptimizationSession(token, optimizationId);
      setSession(data);
      setComparison(data.comparison_score_snapshot);
      setVersionName(`${data.target_role}${data.company_name ? ` - ${data.company_name}` : ""} Draft`);
    } catch (error) {
      setLoadError(formatOptimizationError(error));
    } finally {
      setLoading(false);
    }
  }, [optimizationId]);

  useEffect(() => {
    if (!optimizationId) return;
    let cancelled = false;
    void getClientAccessToken()
      .then((token) => getOptimizationSession(token, optimizationId))
      .then((data) => {
        if (!cancelled) {
          setSession(data);
          setComparison(data.comparison_score_snapshot);
          setVersionName(
            `${data.target_role}${data.company_name ? ` - ${data.company_name}` : ""} Draft`,
          );
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(formatOptimizationError(error));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [optimizationId]);

  async function handleReview(
    recId: string,
    action: "accept" | "reject" | "edit" | "reset",
    editedContent?: string,
  ) {
    if (!session || busyRecId) return;
    setBusyRecId(recId);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await reviewRecommendation(token, session.id, recId, {
        action,
        user_edited_content: editedContent ?? null,
        expected_revision: session.revision,
      });
      setSession(updated);
      setComparison(updated.comparison_score_snapshot);
      setEditingRecId(null);
    } catch (error) {
      setActionError(formatOptimizationError(error));
    } finally {
      setBusyRecId(null);
    }
  }

  async function handleRegenerate(recId: string) {
    if (!session || busyRecId) return;
    setBusyRecId(recId);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await regenerateRecommendation(token, session.id, recId, {
        consent_external_ai: true,
        expected_revision: session.revision,
      });
      setSession(updated);
      setComparison(updated.comparison_score_snapshot);
    } catch (error) {
      setActionError(formatOptimizationError(error));
    } finally {
      setBusyRecId(null);
    }
  }

  async function handleCompare() {
    if (!session || comparing) return;
    setComparing(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const result = await compareOptimizationScores(token, session.id);
      setComparison(result);
    } catch (error) {
      setActionError(formatOptimizationError(error));
    } finally {
      setComparing(false);
    }
  }

  async function handleSaveVersion() {
    if (!session || saving || versionName.trim().length < 2) return;
    setSaving(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const version = await saveResumeVersion(token, session.id, {
        version_name: versionName.trim(),
        expected_revision: session.revision,
      });
      setSavedVersionId(version.id);
      setSaveOpen(false);
      router.push("/builder");
    } catch (error) {
      setActionError(formatOptimizationError(error));
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  if (loadError || !session) {
    return (
      <ErrorState
        title="Unable to load optimization session"
        description={loadError ?? "Optimization session was not found."}
        action={
          <Button variant="outline" size="sm" onClick={() => void loadSession()}>
            Retry
          </Button>
        }
      />
    );
  }

  const acceptedCount = session.recommendations.filter(
    (r) => r.review_status === "accepted" || r.review_status === "edited",
  ).length;
  const filteredRecs = session.recommendations.filter((rec) => {
    if (filter === "pending") return rec.review_status === "pending";
    if (filter === "accepted")
      return rec.review_status === "accepted" || rec.review_status === "edited";
    if (filter === "rejected") return rec.review_status === "rejected";
    if (filter === "advisory")
      return (
        rec.operation_type === "advisory_only" ||
        rec.operation_type === "request_clarification" ||
        rec.validation_status !== "valid"
      );
    return true;
  });

  const baselineScore = session.baseline_score_snapshot.overall_rolefit_score;
  const draftScore = comparison?.draft.overall_rolefit_score;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href={`/analysis/${session.analysis_id}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Analysis</span>
        </Link>
        <Link
          href="/builder"
          className={buttonClassName({ variant: "outline", size: "sm" })}
        >
          <Layers className="size-4" aria-hidden="true" />
          <span>Saved Versions</span>
        </Link>
      </div>

      <PageHeader
        eyebrow="Evidence-Linked Optimization"
        title={session.target_role}
        description={`${session.company_name ? `${session.company_name} · ` : ""}Resume: ${session.resume_display_name} · Revision ${session.revision} · ${acceptedCount} of ${session.recommendations.length} applied`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              loading={comparing}
              onClick={() => void handleCompare()}
              leftIcon={<RefreshCw className="size-4" />}
            >
              Compare draft score
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => setSaveOpen(true)}
              leftIcon={<Save className="size-4" />}
            >
              Save version
            </Button>
          </div>
        }
      />

      {session.profile_changed_since_analysis && (
        <div className="flex items-start gap-2.5 rounded-lg border border-warning/40 bg-warning/10 p-3.5 text-xs text-ink">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
          <div>
            <p className="font-semibold text-navy">
              Your candidate profile was updated after this analysis
            </p>
            <p className="mt-0.5 text-muted">
              This session uses the immutable snapshot from the original analysis.{" "}
              <Link href="/analysis/new" className="font-medium text-teal underline">
                Run a new analysis
              </Link>{" "}
              to optimize against your latest profile edits.
            </p>
          </div>
        </div>
      )}

      {session.warnings.length > 0 && (
        <div className="space-y-1 rounded-lg border border-line bg-canvas p-3.5 text-xs text-muted">
          {session.warnings.map((w, idx) => (
            <p key={idx} className="flex items-start gap-2">
              <Info className="mt-0.5 size-3.5 shrink-0 text-navy" aria-hidden="true" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}

      {actionError && <ErrorState title="Action failed" description={actionError} />}
      {savedVersionId && (
        <div className="rounded-lg border border-success/40 bg-success/10 p-3 text-xs text-ink">
          Saved resume version! View it in{" "}
          <Link href="/builder" className="font-semibold text-teal underline">
            Resume Builder
          </Link>
          .
        </div>
      )}

      {/* Comparable Before vs After Score Card */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Comparable Alignment Assessment</CardTitle>
          <CardDescription>
            Deterministic M5 scoring using identical effective weights. Advisory alignment metric,
            not a hiring probability.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-line bg-canvas p-3.5">
              <p className="text-xs text-muted">Baseline RoleFit Score</p>
              <p className="mt-1 text-2xl font-semibold text-navy">
                {baselineScore !== null ? `${baselineScore.toFixed(1)}%` : "N/A"}
              </p>
            </div>
            <div className="rounded-lg border border-line bg-canvas p-3.5">
              <p className="text-xs text-muted">Current Draft Score</p>
              <p className="mt-1 text-2xl font-semibold text-teal">
                {draftScore !== undefined && draftScore !== null
                  ? `${draftScore.toFixed(1)}%`
                  : "Not calculated"}
              </p>
            </div>
            <div className="rounded-lg border border-line bg-canvas p-3.5">
              <p className="text-xs text-muted">Net Change</p>
              <p className="mt-1 text-2xl font-semibold text-navy">
                {comparison?.score_delta !== null && comparison?.score_delta !== undefined
                  ? `${comparison.score_delta >= 0 ? "+" : ""}${comparison.score_delta.toFixed(1)}`
                  : "—"}
              </p>
            </div>
          </div>
          {comparison?.draft.note && (
            <p className="mt-3 text-xs text-muted">{comparison.draft.note}</p>
          )}
        </CardContent>
      </Card>

      {/* Workspace Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-2">
        <div className="flex items-center gap-2">
          <Button
            variant={activeTab === "recommendations" ? "primary" : "ghost"}
            size="sm"
            onClick={() => setActiveTab("recommendations")}
          >
            Recommendations ({session.recommendations.length})
          </Button>
          <Button
            variant={activeTab === "draft" ? "primary" : "ghost"}
            size="sm"
            onClick={() => setActiveTab("draft")}
            leftIcon={<FileText className="size-4" />}
          >
            Structured Draft Preview
          </Button>
        </div>

        {activeTab === "recommendations" && (
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                ["all", "All"],
                ["pending", "Pending"],
                ["accepted", "Applied"],
                ["rejected", "Rejected"],
                ["advisory", "Advisory / Flagged"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  filter === key
                    ? "bg-navy text-white"
                    : "bg-surface-subtle text-muted hover:text-navy"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        )}
      </div>

      {activeTab === "draft" ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Current Structured Draft</CardTitle>
            <CardDescription>
              Built deterministically from your baseline extraction plus accepted/edited
              recommendations. Your original uploaded resume remains unchanged.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <DraftPreview doc={session.current_document} />
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {filteredRecs.length === 0 ? (
            <Card>
              <CardContent className="py-8 text-center text-sm text-muted">
                No recommendations match the current filter.
              </CardContent>
            </Card>
          ) : (
            filteredRecs.map((rec) => {
              const isAdvisory =
                rec.operation_type === "advisory_only" ||
                rec.operation_type === "request_clarification";
              const isUnsupported = rec.validation_status === "rejected_unsupported";
              const isBusy = busyRecId === rec.id;
              const isEditing = editingRecId === rec.id;
              const effectiveDisplay =
                rec.review_status === "edited" && rec.user_edited_content
                  ? rec.user_edited_content
                  : rec.suggested_content;

              return (
                <Card key={rec.id}>
                  <CardHeader className="pb-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone="navy">{rec.category.replace(/_/g, " ")}</Badge>
                          <Badge tone={rec.priority === "high" ? "teal" : "neutral"}>
                            {rec.priority} priority
                          </Badge>
                          <Badge tone={validationTone(rec.validation_status)}>
                            {validationLabel(rec.validation_status)}
                          </Badge>
                          <Badge tone={reviewTone(rec.review_status)}>{rec.review_status}</Badge>
                        </div>
                        <p className="text-xs text-muted">
                          Target: <span className="font-medium text-ink">{rec.target_section_id}</span>
                          {rec.target_entry_id ? ` / ${rec.target_entry_id}` : ""} · Operation:{" "}
                          {rec.operation_type.replace(/_/g, " ")}
                        </p>
                      </div>
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-3 text-sm">
                    <p className="text-xs leading-relaxed text-muted">{rec.rationale}</p>

                    {rec.validation_warnings.length > 0 && (
                      <div className="rounded-lg border border-warning/40 bg-warning/10 p-3 text-xs text-ink">
                        <div className="flex items-center gap-1.5 font-semibold text-navy">
                          <ShieldAlert className="size-3.5 text-warning" aria-hidden="true" />
                          <span>Factual validation notices</span>
                        </div>
                        <ul className="mt-1 list-disc space-y-0.5 pl-4 text-muted">
                          {rec.validation_warnings.map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="grid gap-3 md:grid-cols-2">
                      {rec.original_content && (
                        <div className="rounded-lg border border-line bg-canvas p-3">
                          <p className="mb-1 text-[11px] font-semibold tracking-wide text-muted uppercase">
                            Original
                          </p>
                          <p className="text-xs leading-relaxed whitespace-pre-wrap text-ink">
                            {rec.original_content}
                          </p>
                        </div>
                      )}
                      <div
                        className={`rounded-lg border p-3 ${
                          rec.original_content ? "" : "md:col-span-2"
                        } ${
                          rec.review_status === "accepted" || rec.review_status === "edited"
                            ? "border-teal/40 bg-teal/5"
                            : "border-line bg-surface"
                        }`}
                      >
                        <p className="mb-1 text-[11px] font-semibold tracking-wide text-teal uppercase">
                          {isAdvisory ? "Advisory / Clarification" : "Suggested"}
                        </p>
                        {isEditing ? (
                          <div className="space-y-2">
                            <Textarea
                              rows={3}
                              value={editDraft}
                              onChange={(e) => setEditDraft(e.target.value)}
                              disabled={isBusy}
                            />
                            <div className="flex items-center gap-2">
                              <Button
                                variant="primary"
                                size="sm"
                                loading={isBusy}
                                onClick={() => void handleReview(rec.id, "edit", editDraft)}
                              >
                                Save & Apply
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                disabled={isBusy}
                                onClick={() => setEditingRecId(null)}
                              >
                                Cancel
                              </Button>
                            </div>
                          </div>
                        ) : (
                          <p className="text-xs leading-relaxed whitespace-pre-wrap text-ink">
                            {effectiveDisplay}
                          </p>
                        )}
                      </div>
                    </div>

                    {(rec.candidate_evidence_references.length > 0 ||
                      rec.job_requirement_references.length > 0) && (
                      <div className="rounded-lg border border-line bg-canvas/60 p-3 text-xs">
                        {rec.candidate_evidence_references.length > 0 && (
                          <p className="text-muted">
                            <span className="font-semibold text-navy">Candidate evidence: </span>
                            {rec.candidate_evidence_references
                              .map((e) => `“${e.source_excerpt}”`)
                              .join("; ")}
                          </p>
                        )}
                        {rec.job_requirement_references.length > 0 && (
                          <p className="mt-1 text-muted">
                            <span className="font-semibold text-navy">Job requirements: </span>
                            {rec.job_requirement_references.join(", ")}
                          </p>
                        )}
                      </div>
                    )}

                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      {!isAdvisory && !isUnsupported && rec.review_status !== "accepted" && (
                        <Button
                          variant="primary"
                          size="sm"
                          loading={isBusy}
                          onClick={() => void handleReview(rec.id, "accept")}
                          leftIcon={<Check className="size-3.5" />}
                        >
                          Accept
                        </Button>
                      )}
                      {!isAdvisory && (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={isBusy}
                          onClick={() => {
                            setEditingRecId(rec.id);
                            setEditDraft(effectiveDisplay);
                          }}
                          leftIcon={<Edit3 className="size-3.5" />}
                        >
                          Edit
                        </Button>
                      )}
                      {rec.review_status !== "rejected" && (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={isBusy}
                          onClick={() => void handleReview(rec.id, "reject")}
                          leftIcon={<X className="size-3.5" />}
                        >
                          Reject
                        </Button>
                      )}
                      {rec.review_status !== "pending" && (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={isBusy}
                          onClick={() => void handleReview(rec.id, "reset")}
                          leftIcon={<RotateCcw className="size-3.5" />}
                        >
                          Undo
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={isBusy}
                        onClick={() => void handleRegenerate(rec.id)}
                        leftIcon={<RefreshCw className="size-3.5" />}
                      >
                        Regenerate
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              );
            })
          )}
        </div>
      )}

      <Dialog open={saveOpen} onOpenChange={(o) => !saving && setSaveOpen(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Save optimized resume version</DialogTitle>
            <DialogDescription>
              Saves an immutable snapshot of your current structured draft ({acceptedCount}{" "}
              recommendation(s) applied). Your original uploaded resume remains unchanged.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <label htmlFor="version-name" className="mb-1.5 block text-xs font-medium text-navy">
                Version name
              </label>
              <Input
                id="version-name"
                value={versionName}
                maxLength={160}
                onChange={(e) => setVersionName(e.target.value)}
                disabled={saving}
              />
            </div>
            {comparison?.draft.overall_rolefit_score !== undefined &&
              comparison?.draft.overall_rolefit_score !== null && (
                <p className="flex items-center gap-1.5 text-xs text-muted">
                  <CheckCircle2 className="size-3.5 text-teal" aria-hidden="true" />
                  Draft RoleFit score snapshot:{" "}
                  <span className="font-semibold text-navy">
                    {comparison.draft.overall_rolefit_score.toFixed(1)}%
                  </span>
                </p>
              )}
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              size="md"
              disabled={saving}
              onClick={() => setSaveOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="md"
              loading={saving}
              disabled={saving || versionName.trim().length < 2}
              onClick={() => void handleSaveVersion()}
            >
              Save version
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
