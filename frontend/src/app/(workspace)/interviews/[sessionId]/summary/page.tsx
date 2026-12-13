"use client";

import { ArrowLeft, CheckCircle2, Clock, Info, Plus } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatDurationSeconds,
  formatInterviewError,
  getInterviewSummary,
  type InterviewCompletionSummary,
} from "@/services/interviews";

export default function InterviewSummaryPage() {
  const params = useParams<{ sessionId: string }>();
  const sessionId = params?.sessionId ?? "";

  const [summary, setSummary] = useState<InterviewCompletionSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!sessionId) return;
    let cancelled = false;
    void getClientAccessToken()
      .then((token) => getInterviewSummary(token, sessionId))
      .then((data) => {
        if (!cancelled) setSummary(data);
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
          <Link
            href="/interviews/new"
            className={buttonClassName({ variant: "primary", size: "sm" })}
          >
            <Plus className="size-4" aria-hidden="true" />
            <span>New Interview</span>
          </Link>
        }
      />

      <div className="flex items-start gap-2.5 rounded-lg border border-line bg-canvas p-3.5 text-xs text-muted">
        <Info className="mt-0.5 size-4 shrink-0 text-navy" aria-hidden="true" />
        <p>
          Your answers are saved and ready for{" "}
          <span className="font-semibold text-navy">Milestone 9</span>. Detailed AI rubric
          evaluation, correctness ratings, and performance scores are not yet generated in this
          release.
        </p>
      </div>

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
