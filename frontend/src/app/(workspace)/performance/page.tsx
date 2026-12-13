"use client";

import { ArrowRight, BarChart3, BookOpen, Info } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { ProgressBar } from "@/components/ui/progress-indicator";
import { SkeletonCard } from "@/components/ui/skeleton";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatEvaluationError,
  formatScoreOrUnavailable,
  getPerformanceOverview,
  listPerformanceReports,
  type PerformanceOverview,
  type PerformanceReportSummary,
} from "@/services/evaluations";

export default function PerformancePage() {
  const [overview, setOverview] = useState<PerformanceOverview | null>(null);
  const [reports, setReports] = useState<PerformanceReportSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [roleFilter, setRoleFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [difficultyFilter, setDifficultyFilter] = useState("");

  useEffect(() => {
    let cancelled = false;
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          getPerformanceOverview(token),
          listPerformanceReports(token, {
            limit: 30,
            role: roleFilter || undefined,
            interview_type: typeFilter || undefined,
            difficulty: difficultyFilter || undefined,
          }),
        ]),
      )
      .then(([ov, repList]) => {
        if (!cancelled) {
          setOverview(ov);
          setReports(repList.items);
        }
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
  }, [roleFilter, typeFilter, difficultyFilter]);

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Preparation"
        title="Interview Performance"
        description="Review evaluated mock interview reports, category averages, and study recommendations. Resume-alignment scores remain separate."
        actions={
          <Link
            href="/interviews/new"
            className={buttonClassName({ variant: "primary", size: "sm" })}
          >
            <span>New Mock Interview</span>
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        }
      />

      {error && <ErrorState title="Unable to load performance data" description={error} />}

      {!overview ||
      (overview.evaluated_interviews_count === 0 &&
        overview.failed_evaluations_count === 0 &&
        reports.length === 0) ? (
        <EmptyState
          icon={<BarChart3 className="size-6" />}
          title="No evaluated interviews yet"
          description="Complete a mock interview and request an AI evaluation on its summary page to view scores, feedback, and study recommendations."
          action={
            <Link
              href="/interviews"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              Open Mock Interviews
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Evaluated Interviews</CardDescription>
                <CardTitle className="text-2xl text-navy">
                  {overview.evaluated_interviews_count}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Average Primary Quality</CardDescription>
                <CardTitle className="text-2xl text-teal">
                  {formatScoreOrUnavailable(overview.average_primary_answer_quality)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Average Answer Coverage</CardDescription>
                <CardTitle className="text-2xl text-navy">
                  {formatScoreOrUnavailable(overview.average_primary_answer_coverage)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Awaiting / Failed</CardDescription>
                <CardTitle className="text-base text-navy">
                  {overview.awaiting_evaluation_count} awaiting · {overview.failed_evaluations_count}{" "}
                  failed
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          {overview.evaluated_interviews_count > 0 ? (
            <div className="flex items-start gap-2 rounded-lg border border-line bg-canvas p-3 text-xs text-muted">
              <Info className="mt-0.5 size-4 shrink-0 text-navy" aria-hidden="true" />
              <p>
                {overview.evaluated_interviews_count === 1
                  ? "Single evaluated interview baseline recorded. Complete additional interviews to observe chronological trends across comparable sessions."
                  : `Showing chronological metrics across ${overview.evaluated_interviews_count} evaluated interviews (${overview.successfully_evaluated_count} complete, ${overview.partially_evaluated_count} partial). Practice scores reflect AI-assisted rubric feedback, not real-world hiring probabilities.`}
              </p>
            </div>
          ) : (
            <div className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-xs text-navy">
              <Info className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
              <p>
                No interviews have been successfully evaluated yet. Failed evaluation runs do not
                count toward evaluated totals or baseline scores—open an interview summary below to
                retry evaluation.
              </p>
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {overview.category_averages.length > 0 && (
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm">Category Averages</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  {overview.category_averages.map((cat) => (
                    <div key={cat.category} className="space-y-1">
                      <div className="flex justify-between">
                        <span className="font-semibold text-navy uppercase">
                          {cat.category.replace(/_/g, " ")}
                        </span>
                        <span className="text-muted">
                          {cat.mean_score.toFixed(1)}% ({cat.sample_count} session(s))
                        </span>
                      </div>
                      <ProgressBar value={cat.mean_score} label={cat.category} />
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}

            {overview.top_study_topics.length > 0 && (
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <BookOpen className="size-4 text-teal" aria-hidden="true" />
                    <span>Frequent Study Topics</span>
                  </CardTitle>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2 text-xs">
                  {overview.top_study_topics.map((t) => (
                    <Link
                      key={t.topic}
                      href={`/interviews/new?topic=${encodeURIComponent(t.topic)}`}
                      className="inline-flex items-center gap-1.5 rounded-full border border-line bg-canvas px-3 py-1 font-medium text-navy hover:border-teal"
                    >
                      <span>{t.topic}</span>
                      <Badge tone="neutral">{t.occurrences}×</Badge>
                    </Link>
                  ))}
                </CardContent>
              </Card>
            )}
          </div>

          {/* Filters + Report History */}
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-navy">
                Performance Reports ({reports.length})
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <Input
                  placeholder="Filter by role..."
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                  className="w-40 text-xs"
                />
                <select
                  aria-label="Filter by interview type"
                  value={typeFilter}
                  onChange={(e) => setTypeFilter(e.target.value)}
                  className="rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                >
                  <option value="">All types</option>
                  <option value="mixed">Mixed</option>
                  <option value="technical">Technical</option>
                  <option value="behavioral">Behavioral</option>
                  <option value="project_based">Project-Based</option>
                  <option value="resume_based">Resume-Based</option>
                  <option value="role_specific">Role-Specific</option>
                </select>
                <select
                  aria-label="Filter by difficulty"
                  value={difficultyFilter}
                  onChange={(e) => setDifficultyFilter(e.target.value)}
                  className="rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                >
                  <option value="">All difficulties</option>
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                  <option value="adaptive">Adaptive</option>
                </select>
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              {reports.map((rep) => (
                <Card key={rep.id}>
                  <CardHeader className="pb-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <CardTitle className="text-base">{rep.target_role}</CardTitle>
                        <CardDescription>
                          {rep.company ? `${rep.company} · ` : ""}
                          {rep.interview_type.replace(/_/g, " ")} · {rep.difficulty}
                        </CardDescription>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {rep.evaluation_status === "partially_completed" && (
                          <Badge tone="warning">Provisional</Badge>
                        )}
                        <Badge tone="teal">
                          {formatScoreOrUnavailable(rep.primary_answer_quality)}
                        </Badge>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="flex items-center justify-between gap-2 text-xs text-muted">
                    <span>
                      Coverage: {rep.primary_answer_coverage.toFixed(0)}% ·{" "}
                      {new Date(rep.created_at).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        year: "numeric",
                      })}
                    </span>
                    <Link
                      href={`/interviews/${rep.session_id}/report`}
                      className="font-semibold text-navy hover:underline"
                    >
                      View report →
                    </Link>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
