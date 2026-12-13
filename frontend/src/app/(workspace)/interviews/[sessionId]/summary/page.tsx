"use client";

import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  Clock,
  Info,
  Plus,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatEvaluationError,
  getLatestSessionEvaluation,
  requestInterviewEvaluation,
  retryInterviewEvaluation,
  type EvaluationRun,
} from "@/services/evaluations";
import {
  formatDurationSeconds,
  formatInterviewError,
  getInterviewSummary,
  type InterviewCompletionSummary,
} from "@/services/interviews";

export default function InterviewSummaryPage() {
  const params = useParams<{ sessionId: string }>();
  const router = useRouter();
  const sessionId = params?.sessionId ?? "";

  const [summary, setSummary] = useState<InterviewCompletionSummary | null>(null);
  const [evalRun, setEvalRun] = useState<EvaluationRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [consent, setConsent] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);

  useEffect(() => {
    if (!sessionId) return;
    let cancelled = false;
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          getInterviewSummary(token, sessionId),
          getLatestSessionEvaluation(token, sessionId),
        ]),
      )
      .then(([sumData, runData]) => {
        if (!cancelled) {
          setSummary(sumData);
          setEvalRun(runData);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(formatInterviewError(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  async function handleGenerateEvaluation() {
    if (!consent || evaluating) return;
    setEvaluating(true);
    setEvalError(null);
    try {
      const token = await getClientAccessToken();
      const run = await requestInterviewEvaluation(token, sessionId, {
        consent_external_ai: true,
      });
      setEvalRun(run);
      if (run.report) {
        router.push(`/interviews/${sessionId}/report`);
      }
    } catch (err) {
      setEvalError(formatEvaluationError(err));
    } finally {
      setEvaluating(false);
    }
  }

  async function handleRetry() {
    if (!evalRun || evaluating) return;
    setEvaluating(true);
    setEvalError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await retryInterviewEvaluation(token, evalRun.id, {
        consent_external_ai: true,
      });
      setEvalRun(updated);
    } catch (err) {
      setEvalError(formatEvaluationError(err));
    } finally {
      setEvaluating(false);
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

  if (error || !summary) {
    return (
      <ErrorState
        title="Unable to load interview summary"
        description={error ?? "Summary was not found."}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/interviews"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Mock Interviews</span>
        </Link>
      </div>

      <PageHeader
        eyebrow="Interview Completed"
        title={summary.target_role}
        description={`${summary.company ? `${summary.company} · ` : ""}${summary.interview_type.replace(/_/g, " ")} · ${summary.difficulty} · ${summary.practice_mode.replace(/_/g, " ")}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {evalRun?.report && (
              <Link
                href={`/interviews/${sessionId}/report`}
                className={buttonClassName({ variant: "primary", size: "sm" })}
              >
                <BarChart3 className="size-4" aria-hidden="true" />
                <span>View Performance Report</span>
              </Link>
            )}
            <Link
              href="/interviews/new"
              className={buttonClassName({ variant: "outline", size: "sm" })}
            >
              <Plus className="size-4" aria-hidden="true" />
              <span>New Interview</span>
            </Link>
          </div>
        }
      />

      {/* AI Evaluation Panel */}
      <Card className="border-t-4 border-t-teal">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-base">AI Answer Evaluation & Performance Report</CardTitle>
            {evalRun && (
              <Badge
                tone={
                  evalRun.status === "completed"
                    ? "success"
                    : evalRun.status === "partially_completed"
                      ? "warning"
                      : "danger"
                }
              >
                {evalRun.status.replace(/_/g, " ")}
              </Badge>
            )}
          </div>
          <CardDescription>
            {evalRun
              ? `Evaluated ${evalRun.evaluated_answer_count} of ${evalRun.total_eligible_answers} submitted answer(s)${evalRun.failed_answer_count > 0 ? ` (${evalRun.failed_answer_count} failed)` : ""}.`
              : "Evaluate your submitted answers against category-specific rubrics for criterion scores, grounded feedback, and a personalized study plan."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          {evalError && <ErrorState title="Evaluation failed" description={evalError} />}

          {evalRun ? (
            <div className="flex flex-wrap items-center gap-2">
              {evalRun.report && (
                <Link
                  href={`/interviews/${sessionId}/report`}
                  className={buttonClassName({ variant: "primary", size: "sm" })}
                >
                  <BarChart3 className="size-3.5" aria-hidden="true" />
                  <span>Open Performance Report</span>
                </Link>
              )}
              {evalRun.failed_answer_count > 0 && (
                <Button
                  variant="outline"
                  size="sm"
                  loading={evaluating}
                  onClick={() => void handleRetry()}
                  leftIcon={<RefreshCw className="size-3.5" />}
                >
                  Retry failed ({evalRun.failed_answer_count})
                </Button>
              )}
              {evalRun.status === "partially_completed" && (
                <span className="inline-flex items-center gap-1 text-warning">
                  <AlertTriangle className="size-3.5" aria-hidden="true" />
                  Partial evaluation — retry to score remaining answers.
                </span>
              )}
            </div>
          ) : (
            <>
              <div className="flex items-start gap-2 rounded-lg border border-line bg-canvas p-3 text-muted">
                <Info className="mt-0.5 size-4 shrink-0 text-navy" aria-hidden="true" />
                <p>
                  Only submitted answers ({summary.answered_questions}) will be sent to RoleFit&apos;s
                  AI provider for educational rubric feedback. Skipped questions (
                  {summary.skipped_questions}) are not evaluated. AI practice scores do not
                  represent employer hiring decisions.
                </p>
              </div>
              <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-line bg-surface p-3 text-ink">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  disabled={evaluating}
                  className="mt-0.5 size-4 accent-teal"
                />
                <span>
                  I consent to sending my submitted interview answers and question context to
                  RoleFit&apos;s configured external AI provider for educational evaluation.
                </span>
              </label>
              <Button
                variant="primary"
                size="md"
                loading={evaluating}
                disabled={!consent || evaluating}
                onClick={() => void handleGenerateEvaluation()}
                leftIcon={<Sparkles className="size-4" />}
              >
                Generate AI Evaluation
              </Button>
            </>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Answered</CardDescription>
            <CardTitle className="text-2xl text-teal">{summary.answered_questions}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Skipped</CardDescription>
            <CardTitle className="text-2xl text-navy">{summary.skipped_questions}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Follow-ups</CardDescription>
            <CardTitle className="text-2xl text-navy">{summary.followup_questions}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Active Duration</CardDescription>
            <CardTitle className="flex items-center gap-1.5 text-xl text-navy">
              <Clock className="size-4 text-teal" aria-hidden="true" />
              {formatDurationSeconds(summary.active_duration_seconds)}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-navy">
          Submitted Responses ({summary.total_questions})
        </h2>
        {summary.questions_and_answers.map((item) => (
          <Card key={item.id}>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone="navy">Q{item.sequence_number}</Badge>
                  <Badge tone="teal">{item.category.replace(/_/g, " ")}</Badge>
                  {item.is_followup && <Badge tone="warning">Follow-up</Badge>}
                </div>
                <Badge tone={item.answer_status === "submitted" ? "success" : "neutral"}>
                  {item.answer_status}
                </Badge>
              </div>
              <CardTitle className="pt-1 text-sm">{item.question_text}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs">
              {item.answer_text.trim() ? (
                <p className="rounded-lg border border-line bg-canvas p-3 leading-relaxed whitespace-pre-wrap text-ink">
                  {item.answer_text}
                </p>
              ) : (
                <p className="italic text-muted">No response submitted (skipped).</p>
              )}
              {item.submitted_at && (
                <p className="mt-2 flex items-center gap-1 text-[11px] text-muted">
                  <CheckCircle2 className="size-3 text-success" aria-hidden="true" />
                  Submitted{" "}
                  {new Date(item.submitted_at).toLocaleString("en-US", {
                    month: "short",
                    day: "numeric",
                    hour: "numeric",
                    minute: "2-digit",
                  })}
                </p>
              )}
            </CardContent>
          </Card>
        ))}
      </section>
    </div>
  );
}
