"use client";

import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Info,
  RefreshCw,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { ProgressBar } from "@/components/ui/progress-indicator";
import { SkeletonCard } from "@/components/ui/skeleton";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatEvaluationError,
  formatScoreOrUnavailable,
  getLatestSessionEvaluation,
  retryInterviewEvaluation,
  type AnswerEvaluationItem,
  type EvaluationRun,
} from "@/services/evaluations";

function AnswerReviewCard({ item }: { item: AnswerEvaluationItem }) {
  const [expanded, setExpanded] = useState(false);
  const isSkipped = item.status === "skipped";
  const isFailed = item.status === "failed" || item.status === "unavailable";

  return (
    <Card>
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded((p) => !p)}
        className="flex w-full cursor-pointer items-start justify-between gap-3 p-4 text-left hover:bg-canvas/50"
      >
        <div className="flex min-w-0 items-start gap-2.5">
          {expanded ? (
            <ChevronDown className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
          ) : (
            <ChevronRight className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
          )}
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone="navy">Q{item.sequence_number}</Badge>
              <Badge tone="teal">{item.category.replace(/_/g, " ")}</Badge>
              <Badge tone="neutral">{item.difficulty}</Badge>
              {item.is_followup && <Badge tone="warning">Follow-up</Badge>}
            </div>
            <p className="text-sm font-semibold text-navy">{item.question_text}</p>
          </div>
        </div>
        <div className="shrink-0">
          {isSkipped ? (
            <Badge tone="neutral">Skipped · Not assessed</Badge>
          ) : isFailed ? (
            <Badge tone="danger">Evaluation unavailable</Badge>
          ) : (
            <Badge tone="teal">{formatScoreOrUnavailable(item.weighted_score)}</Badge>
          )}
        </div>
      </button>

      {expanded && (
        <CardContent className="space-y-4 border-t border-line pt-4 text-xs">
          <div>
            <p className="mb-1 font-semibold text-navy uppercase">Your Answer</p>
            {item.submitted_answer.trim() ? (
              <p className="rounded border border-line bg-canvas p-3 whitespace-pre-wrap text-ink">
                {item.submitted_answer}
              </p>
            ) : (
              <p className="italic text-muted">Skipped — no answer submitted.</p>
            )}
          </div>

          {!isSkipped && !isFailed && (
            <>
              <div>
                <p className="mb-1 font-semibold text-navy uppercase">Feedback</p>
                <p className="leading-relaxed text-ink">{item.feedback}</p>
              </div>

              {item.criterion_assessments.length > 0 && (
                <div className="space-y-2">
                  <p className="font-semibold text-navy uppercase">
                    Rubric Breakdown ({item.rubric_id})
                  </p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {item.criterion_assessments.map((c) => (
                      <div key={c.criterion_id} className="rounded border border-line bg-surface p-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-navy">{c.label}</span>
                          <Badge tone={c.applicable ? "teal" : "neutral"}>
                            {c.applicable ? `${c.rating}/100 (${c.effective_weight}%)` : "N/A"}
                          </Badge>
                        </div>
                        <p className="mt-1 text-muted">{c.explanation}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {item.evidence_references.length > 0 && (
                <div>
                  <p className="mb-1 font-semibold text-navy uppercase">Grounded Answer Excerpts</p>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted">
                    {item.evidence_references.map((ev, i) => (
                      <li key={i}>&ldquo;{ev}&rdquo;</li>
                    ))}
                  </ul>
                </div>
              )}

              {item.concept_assessments.length > 0 && (
                <div className="space-y-1.5">
                  <p className="font-semibold text-navy uppercase">Concept Coverage</p>
                  <div className="flex flex-wrap gap-1.5">
                    {item.concept_assessments.map((ca, i) => (
                      <Badge
                        key={i}
                        tone={
                          ca.status === "demonstrated" || ca.status === "alternative_valid"
                            ? "success"
                            : ca.status === "incorrect"
                              ? "danger"
                              : "warning"
                        }
                      >
                        {ca.concept}: {ca.status.replace(/_/g, " ")}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {item.suggested_answer && (
                <div>
                  <p className="mb-1 font-semibold text-teal uppercase">
                    Educational Sample Answer
                  </p>
                  <p className="rounded border border-teal/30 bg-teal/5 p-3 leading-relaxed whitespace-pre-wrap text-ink">
                    {item.suggested_answer}
                  </p>
                </div>
              )}
            </>
          )}
        </CardContent>
      )}
    </Card>
  );
}

export default function InterviewReportPage() {
  const params = useParams<{ sessionId: string }>();
  const sessionId = params?.sessionId ?? "";

  const [run, setRun] = useState<EvaluationRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  useEffect(() => {
    if (!sessionId) return;
    let cancelled = false;
    void getClientAccessToken()
      .then((token) => getLatestSessionEvaluation(token, sessionId))
      .then((data) => {
        if (!cancelled) setRun(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(formatEvaluationError(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  async function handleRetry() {
    if (!run || retrying) return;
    setRetrying(true);
    try {
      const token = await getClientAccessToken();
      const updated = await retryInterviewEvaluation(token, run.id, {
        consent_external_ai: true,
      });
      setRun(updated);
    } catch (err) {
      setError(formatEvaluationError(err));
    } finally {
      setRetrying(false);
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

  if (error || !run || !run.report) {
    return (
      <div className="space-y-4">
        <Link
          href={`/interviews/${sessionId}/summary`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Summary</span>
        </Link>
        <ErrorState
          title="Performance report unavailable"
          description={error ?? "No evaluation report exists yet for this interview."}
        />
      </div>
    );
  }

  const report = run.report;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href={`/interviews/${sessionId}/summary`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Summary</span>
        </Link>
        <Link
          href="/performance"
          className={buttonClassName({ variant: "outline", size: "sm" })}
        >
          <span>All Performance Reports</span>
          <ArrowRight className="size-3.5" aria-hidden="true" />
        </Link>
      </div>

      <PageHeader
        eyebrow={`${run.status === "partially_completed" ? "Provisional Report · " : ""}AI Practice Report · ${report.scoring_methodology_version}`}
        title={report.target_role}
        description={`${report.company ? `${report.company} · ` : ""}${report.interview_type.replace(/_/g, " ")} · ${report.difficulty} · Evaluated ${new Date(report.created_at).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}`}
        actions={
          run.failed_answer_count > 0 ? (
            <Button
              variant="outline"
              size="sm"
              loading={retrying}
              onClick={() => void handleRetry()}
              leftIcon={<RefreshCw className="size-3.5" />}
            >
              Retry failed ({run.failed_answer_count})
            </Button>
          ) : undefined
        }
      />

      {run.status === "partially_completed" && (
        <div className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning/10 p-3 text-xs text-ink">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
          <span>
            <strong>Provisional partial evaluation:</strong> {run.evaluated_answer_count} of{" "}
            {run.total_eligible_answers} submitted answers evaluated (
            {run.total_eligible_answers > 0
              ? Math.round((run.evaluated_answer_count / run.total_eligible_answers) * 100)
              : 0}
            % evaluation completion; {run.failed_answer_count} failed). These provisional metrics
            are not final interview scores until all submitted answers are evaluated—use{" "}
            <strong>Retry failed</strong> above to evaluate remaining answers while preserving
            completed scores.
          </span>
        </div>
      )}

      {/* Score Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>
              {run.status === "partially_completed"
                ? "Provisional Primary Quality"
                : "Primary Answer Quality"}
            </CardDescription>
            <CardTitle className="text-2xl text-teal">
              {formatScoreOrUnavailable(report.primary_answer_quality)}
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 text-xs text-muted">
            {run.status === "partially_completed"
              ? `Provisional mean across ${run.evaluated_answer_count} of ${run.total_eligible_answers} evaluated answers.`
              : "Mean score of evaluated submitted primary answers."}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Answer Submission Coverage</CardDescription>
            <CardTitle className="text-2xl text-navy">
              {report.primary_answer_coverage.toFixed(1)}%
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 text-xs text-muted">
            {report.completion_statistics.answered_questions ?? 0} of{" "}
            {report.completion_statistics.primary_questions ?? 0} primary questions submitted ·{" "}
            {run.evaluated_answer_count}/{run.total_eligible_answers} eligible answers evaluated.
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>
              {run.status === "partially_completed"
                ? "Provisional Coverage-Adjusted"
                : "Coverage-Adjusted Score"}
            </CardDescription>
            <CardTitle className="text-2xl text-navy">
              {formatScoreOrUnavailable(report.primary_coverage_adjusted_score)}
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 text-xs text-muted">
            Primary answer quality × primary answer coverage.
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Follow-up Performance</CardDescription>
            <CardTitle className="text-2xl text-navy">
              {formatScoreOrUnavailable(report.followup_answer_quality)}
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 text-xs text-muted">
            Evaluated separately from primary questions.
          </CardContent>
        </Card>
      </div>

      {/* Category Breakdown */}
      {report.category_scores.length > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Category Performance</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {report.category_scores.map((cat) => (
              <div key={cat.category} className="space-y-1 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-navy uppercase">
                    {cat.category.replace(/_/g, " ")}
                  </span>
                  <span className="text-muted">
                    {formatScoreOrUnavailable(cat.mean_score)} · {cat.evaluated}/{cat.total_primary}{" "}
                    evaluated ({cat.skipped} skipped)
                  </span>
                </div>
                <ProgressBar value={cat.mean_score ?? 0} label={cat.category} />
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Strengths & Improvement Areas */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <CheckCircle2 className="size-4 text-success" aria-hidden="true" />
              <span>Demonstrated Strengths</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs">
            {report.strengths.length > 0 ? (
              <ul className="list-disc space-y-1.5 pl-4 text-ink">
                {report.strengths.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">No evaluated strengths recorded for this session.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <AlertTriangle className="size-4 text-warning" aria-hidden="true" />
              <span>Areas for Improvement</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs">
            {report.improvement_areas.length > 0 ? (
              <ul className="list-disc space-y-1.5 pl-4 text-ink">
                {report.improvement_areas.map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">No improvement areas recorded.</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Personalized Preparation Plan */}
      {report.preparation_plan.length > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <BookOpen className="size-4 text-teal" aria-hidden="true" />
              <span>Personalized Preparation Plan</span>
            </CardTitle>
            <CardDescription>
              Prioritized from incorrect or omitted concepts in your evaluated responses.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {report.preparation_plan.map((item, idx) => (
              <div
                key={idx}
                className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-line bg-canvas p-3.5"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-navy">{item.topic}</span>
                    <Badge tone={item.priority === "high" ? "warning" : "neutral"}>
                      {item.priority} priority
                    </Badge>
                    {item.estimated_study_minutes && (
                      <Badge tone="neutral">~{item.estimated_study_minutes}m</Badge>
                    )}
                  </div>
                  <p className="text-muted">{item.reason}</p>
                  <p className="text-ink">{item.suggested_activity}</p>
                </div>
                <Link
                  href={`/interviews/new?topic=${encodeURIComponent(item.topic)}`}
                  className={buttonClassName({ variant: "outline", size: "sm" })}
                >
                  Practice this topic
                </Link>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Question-by-Question Review */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-navy">
          Question-by-Question Review ({report.answers.length})
        </h2>
        {report.answers.map((ans) => (
          <AnswerReviewCard key={ans.question_id} item={ans} />
        ))}
      </section>

      {report.assessment_limitations.length > 0 && (
        <div className="flex items-start gap-2 rounded-lg border border-line bg-canvas p-3.5 text-xs text-muted">
          <Info className="mt-0.5 size-4 shrink-0 text-navy" aria-hidden="true" />
          <ul className="list-disc space-y-0.5 pl-4">
            {report.assessment_limitations.map((lim, i) => (
              <li key={i}>{lim}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
