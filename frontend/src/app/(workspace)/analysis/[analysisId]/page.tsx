"use client";

import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Info,
  Layers,
  MessageSquareText,
  MinusCircle,
  RefreshCw,
  Trash2,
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
import { PageHeader } from "@/components/ui/page-header";
import { ProgressBar } from "@/components/ui/progress-indicator";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  deleteAnalysis,
  formatAnalysisError,
  formatInterpretationLabel,
  getAnalysis,
  reanalyzeJob,
  type AnalysisResponse,
  type MatchClassification,
  type RequirementMatchResult,
} from "@/services/analyses";
import {
  formatOptimizationError,
  generateOptimizationSession,
} from "@/services/optimizations";

const COMPONENT_LABELS: Record<string, string> = {
  skills: "Skills alignment",
  experience: "Experience alignment",
  keywords: "Keyword alignment",
  ats_readability: "ATS readability heuristic",
};

function getClassificationMeta(c: MatchClassification): {
  label: string;
  tone: BadgeTone;
  icon: typeof CheckCircle2;
  iconClass: string;
} {
  switch (c) {
    case "matched":
      return { label: "Matched", tone: "success", icon: CheckCircle2, iconClass: "text-success" };
    case "underrepresented":
      return {
        label: "Underrepresented",
        tone: "warning",
        icon: AlertTriangle,
        iconClass: "text-warning",
      };
    case "partial_match":
      return {
        label: "Partial match",
        tone: "teal",
        icon: AlertTriangle,
        iconClass: "text-teal",
      };
    case "not_assessable":
      return {
        label: "Not assessable",
        tone: "neutral",
        icon: MinusCircle,
        iconClass: "text-muted",
      };
    default:
      return {
        label: "Not evidenced",
        tone: "neutral",
        icon: MinusCircle,
        iconClass: "text-muted",
      };
  }
}

function getScoreTone(score: number): "success" | "teal" | "warning" {
  if (score >= 85) return "success";
  if (score >= 70) return "teal";
  return "warning";
}

function MatchCard({ item }: { item: RequirementMatchResult }) {
  const [expanded, setExpanded] = useState(false);
  const meta = getClassificationMeta(item.classification);
  const Icon = meta.icon;

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-canvas/60">
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded((p) => !p)}
        className="flex w-full cursor-pointer items-start justify-between gap-3 p-3.5 text-left transition-colors hover:bg-surface-subtle/60"
      >
        <div className="flex min-w-0 items-start gap-2.5">
          {expanded ? (
            <ChevronDown className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
          ) : (
            <ChevronRight className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
          )}
          <Icon className={`mt-0.5 size-4 shrink-0 ${meta.iconClass}`} aria-hidden="true" />
          <div className="min-w-0">
            <p className="text-sm font-medium text-navy">{item.description}</p>
            <p className="mt-0.5 text-xs text-muted">{item.explanation}</p>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
          <Badge tone={item.priority === "required" ? "navy" : "neutral"}>{item.priority}</Badge>
          <Badge tone={meta.tone}>{meta.label}</Badge>
        </div>
      </button>

      {expanded && (
        <div className="space-y-2 border-t border-line bg-surface px-4 py-3 text-xs">
          <p className="text-muted">
            Requirement ID: <code className="font-mono">{item.requirement_id}</code> · Method:{" "}
            <span className="font-medium text-ink">{item.matching_method}</span>
          </p>

          {item.job_evidence.length > 0 && (
            <div>
              <p className="font-semibold text-navy">Job description evidence</p>
              <ul className="mt-1 space-y-1 text-muted">
                {item.job_evidence.map((ev, idx) => (
                  <li key={idx}>“{ev.source_excerpt}”</li>
                ))}
              </ul>
            </div>
          )}

          {item.candidate_evidence.length > 0 ? (
            <div>
              <p className="font-semibold text-navy">Candidate evidence</p>
              <ul className="mt-1 space-y-1 text-ink">
                {item.candidate_evidence.map((ev, idx) => (
                  <li key={idx}>
                    <span className="font-medium">{ev.label}</span>
                    {ev.excerpt ? `: “${ev.excerpt}”` : ""}
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="text-muted">No supporting candidate evidence found.</p>
          )}

          {item.review_warning && (
            <p className="font-medium text-warning">{item.review_warning}</p>
          )}
        </div>
      )}
    </div>
  );
}

export default function AnalysisDetailPage() {
  const params = useParams<{ analysisId: string }>();
  const router = useRouter();
  const analysisId = params?.analysisId ?? "";

  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [showFormula, setShowFormula] = useState(false);

  const [reanalyzing, setReanalyzing] = useState(false);
  const [reanalyzeError, setReanalyzeError] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [optimizeOpen, setOptimizeOpen] = useState(false);
  const [optimizeConsent, setOptimizeConsent] = useState(false);
  const [optimizeFocusNote, setOptimizeFocusNote] = useState("");
  const [optimizing, setOptimizing] = useState(false);
  const [optimizeError, setOptimizeError] = useState<string | null>(null);

  const fetchAnalysis = useCallback(async () => {
    if (!analysisId) return;
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const data = await getAnalysis(token, analysisId);
      setAnalysis(data);
    } catch (error) {
      setLoadError(formatAnalysisError(error));
    } finally {
      setLoading(false);
    }
  }, [analysisId]);

  useEffect(() => {
    if (!analysisId) return;
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) => getAnalysis(token, analysisId, controller.signal))
      .then((data) => {
        if (!controller.signal.aborted) {
          setAnalysis(data);
          setLoadError(null);
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setLoadError(formatAnalysisError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [analysisId]);

  async function handleReanalyze() {
    if (!analysis || reanalyzing) return;
    setReanalyzing(true);
    setReanalyzeError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await reanalyzeJob(token, analysis.id, { consentExternalAi: true });
      setAnalysis(updated);
    } catch (error) {
      setReanalyzeError(formatAnalysisError(error));
    } finally {
      setReanalyzing(false);
    }
  }

  async function handleDelete() {
    if (!analysis || deleting) return;
    setDeleting(true);
    try {
      const token = await getClientAccessToken();
      await deleteAnalysis(token, analysis.id);
      router.replace("/analysis");
    } catch (error) {
      setReanalyzeError(formatAnalysisError(error));
      setDeleting(false);
    }
  }

  async function handleStartOptimization() {
    if (!analysis || !optimizeConsent || optimizing) return;
    setOptimizing(true);
    setOptimizeError(null);
    try {
      const token = await getClientAccessToken();
      const session = await generateOptimizationSession(token, analysis.id, {
        consent_external_ai: true,
        focus_note: optimizeFocusNote.trim() || null,
      });
      router.push(`/optimization/${session.id}`);
    } catch (error) {
      setOptimizeError(formatOptimizationError(error));
      setOptimizing(false);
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

  if (loadError || !analysis) {
    return (
      <div className="space-y-6">
        <Link
          href="/analysis"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Analysis History</span>
        </Link>
        <ErrorState
          title="Could not load analysis"
          description={loadError ?? "This analysis could not be found."}
          action={
            <Button variant="outline" size="sm" onClick={() => void fetchAnalysis()}>
              Try again
            </Button>
          }
        />
      </div>
    );
  }

  const matched = analysis.match_results.filter((m) => m.classification === "matched");
  const partial = analysis.match_results.filter((m) => m.classification === "partial_match");
  const underrepresented = analysis.match_results.filter(
    (m) => m.classification === "underrepresented",
  );
  const notEvidenced = analysis.match_results.filter((m) => m.classification === "not_evidenced");
  const kwDetails = (analysis.assessment_coverage.component_details?.keywords ?? {}) as {
    present_in_resume?: string[];
    supported_but_absent?: string[];
    unsupported?: string[];
  };
  const atsDetails = (analysis.assessment_coverage.component_details?.ats_readability ?? {}) as {
    checks?: Array<{ check: string; passed: boolean; points: number }>;
  };

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/analysis"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Analysis History</span>
        </Link>
      </div>

      <PageHeader
        eyebrow="RoleFit Analysis"
        title={analysis.target_job.role_title}
        description={`${analysis.target_job.company_name ? `${analysis.target_job.company_name} · ` : ""}Resume: ${analysis.resume_display_name} · ${new Date(analysis.created_at).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              loading={reanalyzing}
              onClick={() => void handleReanalyze()}
              leftIcon={<RefreshCw className="size-4" />}
            >
              Reanalyze
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setDeleteOpen(true)}
              leftIcon={<Trash2 className="size-4 text-danger" />}
            >
              Delete
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setOptimizeError(null);
                setOptimizeOpen(true);
              }}
              leftIcon={<Layers className="size-4" />}
            >
              Optimize resume
            </Button>
            <Link
              href={`/interviews/new?analysisId=${analysis.id}`}
              className={buttonClassName({ variant: "outline", size: "sm" })}
            >
              <MessageSquareText className="size-4 text-teal" aria-hidden="true" />
              <span>Mock interview</span>
            </Link>
          </div>
        }
      />

      {reanalyzeError && <ErrorState title="Action failed" description={reanalyzeError} />}

      {/* Overall Score & Advisory Disclaimer */}
      <Card className="border-t-4 border-t-teal">
        <CardHeader className="pb-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold tracking-wide text-teal uppercase">
                  Overall RoleFit Score
                </span>
                <Badge tone="neutral">{formatInterpretationLabel(analysis.interpretation)}</Badge>
              </div>
              <CardTitle className="mt-1 text-lg">
                Deterministic alignment summary ({analysis.scoring_version})
              </CardTitle>
              <CardDescription>
                Assessed components:{" "}
                {(analysis.assessment_coverage.assessed_components ?? []).join(", ") || "none"}.
              </CardDescription>
            </div>
            <div className="flex items-baseline gap-1 rounded-xl border border-line bg-canvas px-4 py-3">
              <span className="text-3xl font-semibold tracking-tight text-navy">
                {analysis.overall_score !== null ? analysis.overall_score.toFixed(1) : "N/A"}
              </span>
              {analysis.overall_score !== null && (
                <span className="text-sm font-medium text-muted">/ 100</span>
              )}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {analysis.overall_score !== null && (
            <ProgressBar
              value={analysis.overall_score}
              label="Overall RoleFit alignment"
              tone={getScoreTone(analysis.overall_score)}
              showValue
            />
          )}

          <div
            role="note"
            className="flex items-start gap-2.5 rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-xs leading-relaxed text-muted"
          >
            <Info className="mt-0.5 size-4 shrink-0 text-teal" aria-hidden="true" />
            <p>
              RoleFit Score is an advisory estimate of alignment with the supplied job description.
              It is not a hiring probability or a guarantee of employer ATS acceptance.
            </p>
          </div>

          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowFormula((p) => !p)}
            aria-expanded={showFormula}
          >
            {showFormula ? "Hide score calculation details" : "Inspect score calculation details"}
          </Button>

          {showFormula && (
            <div className="space-y-3 rounded-xl border border-line bg-canvas p-4 text-xs">
              <p className="font-semibold text-navy">
                Formula: RFS = sum(effective_weight × component_score) · Matching{" "}
                {analysis.matching_version}
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {Object.entries(analysis.component_scores).map(([key, score]) => (
                  <div
                    key={key}
                    className="flex items-center justify-between rounded-lg border border-line bg-surface px-3 py-2"
                  >
                    <span className="font-medium text-ink">{COMPONENT_LABELS[key] ?? key}</span>
                    <span className="text-muted">
                      {score !== null ? `${score.toFixed(1)}%` : "Not assessable"} · Default{" "}
                      {Math.round((analysis.default_weights[key] ?? 0) * 100)}% → Effective{" "}
                      {Math.round((analysis.effective_weights[key] ?? 0) * 100)}%
                    </span>
                  </div>
                ))}
              </div>
              {(analysis.assessment_coverage.not_assessable_components?.length ?? 0) > 0 && (
                <p className="text-warning">
                  Excluded from denominator (insufficient evidence):{" "}
                  {analysis.assessment_coverage.not_assessable_components?.join(", ")}.
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Four Component Score Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {Object.entries(analysis.component_scores).map(([key, score]) => (
          <Card key={key}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between gap-2">
                <CardTitle className="text-sm">{COMPONENT_LABELS[key] ?? key}</CardTitle>
                <span className="text-sm font-semibold text-navy">
                  {score !== null ? `${score.toFixed(1)}%` : "Not assessable"}
                </span>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              {score !== null ? (
                <ProgressBar
                  value={score}
                  label={COMPONENT_LABELS[key] ?? key}
                  tone={getScoreTone(score)}
                />
              ) : (
                <p className="text-xs text-muted">
                  Insufficient requirement data in the job description to score this component.
                </p>
              )}
              <p className="text-xs text-muted">
                Effective weight: {Math.round((analysis.effective_weights[key] ?? 0) * 100)}%
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Warnings */}
      {analysis.warnings.length > 0 && (
        <Card className="border-warning/30 bg-warning-soft/30">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <AlertTriangle className="size-4 text-warning" aria-hidden="true" />
              <span>Analysis limitations & notices ({analysis.warnings.length})</span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-disc space-y-1 pl-5 text-xs text-ink">
              {analysis.warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* Requirement Coverage & Evidence */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Requirement matching & gap analysis</CardTitle>
              <CardDescription>
                Click any requirement to inspect candidate and job-description evidence.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge tone="success">{matched.length} matched</Badge>
              <Badge tone="teal">{partial.length} partial</Badge>
              <Badge tone="warning">{underrepresented.length} underrepresented</Badge>
              <Badge tone="neutral">{notEvidenced.length} not evidenced</Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {analysis.match_results.length === 0 ? (
            <p className="text-sm text-muted">
              No structured requirements were extracted from this job description.
            </p>
          ) : (
            analysis.match_results.map((item) => <MatchCard key={item.requirement_id} item={item} />)
          )}
        </CardContent>
      </Card>

      {/* Keywords & ATS Checks */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Keyword alignment</CardTitle>
            <CardDescription>Deduplicated job keywords vs. your resume text.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div>
              <p className="font-semibold text-navy">Present in resume</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {(kwDetails.present_in_resume ?? []).length > 0 ? (
                  kwDetails.present_in_resume?.map((k) => (
                    <Badge key={k} tone="success">
                      {k}
                    </Badge>
                  ))
                ) : (
                  <span className="text-muted">None detected</span>
                )}
              </div>
            </div>
            {(kwDetails.supported_but_absent?.length ?? 0) > 0 && (
              <div>
                <p className="font-semibold text-navy">Supported in profile but absent in text</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {kwDetails.supported_but_absent?.map((k) => (
                    <Badge key={k} tone="warning">
                      {k}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
            {(kwDetails.unsupported?.length ?? 0) > 0 && (
              <div>
                <p className="font-semibold text-navy">Not evidenced in profile</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {kwDetails.unsupported?.map((k) => (
                    <Badge key={k} tone="neutral">
                      {k}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Document readability checks</CardTitle>
            <CardDescription>
              Heuristic checks from M3 extraction data (not an employer ATS pass guarantee).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-xs">
              {(atsDetails.checks ?? []).map((chk, idx) => (
                <li
                  key={idx}
                  className="flex items-center justify-between rounded-lg border border-line bg-canvas px-3 py-2"
                >
                  <span className="font-medium text-ink">{chk.check.replace(/_/g, " ")}</span>
                  <Badge tone={chk.passed ? "success" : "warning"}>
                    {chk.passed ? `+${chk.points} pts` : "Needs attention"}
                  </Badge>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Improvement Opportunities */}
      <Card>
        <CardHeader>
          <CardTitle>Evidence-based improvement opportunities</CardTitle>
          <CardDescription>
            Actionable steps grounded in your confirmed profile—RoleFit never recommends
            fabricating unsupported qualifications.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {analysis.improvement_opportunities.length === 0 ? (
            <p className="text-sm text-muted">
              No specific improvement items were flagged for this role.
            </p>
          ) : (
            analysis.improvement_opportunities.map((opp, idx) => (
              <div key={idx} className="rounded-lg border border-line bg-canvas/50 p-3.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-navy">{opp.title}</p>
                  <Badge tone={opp.priority === "high" ? "teal" : "neutral"}>
                    {opp.category.replace(/_/g, " ")}
                  </Badge>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-muted">{opp.rationale}</p>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Dialog open={deleteOpen} onOpenChange={(o) => !deleting && setDeleteOpen(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete this analysis?</DialogTitle>
            <DialogDescription>
              This permanently deletes the RoleFit analysis for{" "}
              <span className="font-semibold text-ink">{analysis.target_job.role_title}</span>.
              Your resume and candidate profile remain intact.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              size="md"
              disabled={deleting}
              onClick={() => setDeleteOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="md"
              loading={deleting}
              onClick={() => void handleDelete()}
            >
              Delete analysis
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={optimizeOpen} onOpenChange={(o) => !optimizing && setOptimizeOpen(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Generate evidence-linked optimization</DialogTitle>
            <DialogDescription>
              RoleFit will send your sanitized resume sections and target job requirements to the
              configured AI provider to generate targeted improvement recommendations. Local contact
              information is excluded, and your original uploaded resume remains unchanged.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div>
              <label
                htmlFor="opt-focus-note"
                className="mb-1.5 block text-xs font-medium text-navy"
              >
                Optional focus note
              </label>
              <Textarea
                id="opt-focus-note"
                rows={2}
                maxLength={300}
                placeholder="e.g., Emphasize backend API reliability and PostgreSQL work"
                value={optimizeFocusNote}
                onChange={(e) => setOptimizeFocusNote(e.target.value)}
                disabled={optimizing}
              />
            </div>
            <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-line bg-canvas p-3 text-xs text-ink">
              <input
                type="checkbox"
                className="mt-0.5 size-4 rounded border-line accent-teal"
                checked={optimizeConsent}
                onChange={(e) => setOptimizeConsent(e.target.checked)}
                disabled={optimizing}
              />
              <span>
                I understand my sanitized resume structure and target job requirements will be
                processed by RoleFit&apos;s external AI provider, and I will review all suggestions
                for accuracy before saving.
              </span>
            </label>
            {optimizeError && <ErrorState title="Optimization failed" description={optimizeError} />}
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              size="md"
              disabled={optimizing}
              onClick={() => setOptimizeOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="md"
              loading={optimizing}
              disabled={!optimizeConsent || optimizing}
              onClick={() => void handleStartOptimization()}
            >
              Generate recommendations
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
