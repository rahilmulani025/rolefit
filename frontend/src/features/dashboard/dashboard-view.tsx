"use client";

import {
  ArrowRight,
  Briefcase,
  Eye,
  FileText,
  MessageSquareText,
  Plus,
  Upload,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
import { PageHeader } from "@/components/ui/page-header";
import { SectionHeading } from "@/components/ui/section-heading";
import { AnalysisResultView } from "@/features/analysis/analysis-result-view";
import { ILLUSTRATIVE_SAMPLE_ANALYSIS } from "@/features/analysis/sample-analysis";
import { ResumeStatusBadge } from "@/features/resumes/resume-status-badge";
import {
  formatResumeExtension,
  formatResumeFileSize,
  isResumeSelectable,
  type Resume,
} from "@/services/resumes";
import { type AnalysisSummaryItem } from "@/services/analyses";
import { type PerformanceOverview } from "@/services/evaluations";
import { type InterviewSessionSummary } from "@/services/interviews";

const nextSteps = [
  {
    step: "1",
    title: "Upload your resume",
    description: "Upload a PDF or DOCX resume to extract text and review detected sections.",
    href: "/resumes",
    cta: "Open My Resumes",
  },
  {
    step: "2",
    title: "Select a resume for analysis",
    description: "Choose a processed resume and pair it with a target job description.",
    href: "/analysis/new",
    cta: "Start job analysis",
  },
  {
    step: "3",
    title: "Preview analysis output",
    description: "Inspect how RoleFit will present matched skills, gaps, and recommendations.",
    href: null,
    cta: null,
  },
];

export function DashboardView({
  name,
  profileUnavailable,
  resumeTotal,
  recentResumes,
  resumesUnavailable,
  analysisTotal,
  recentAnalyses,
  analysesUnavailable,
  savedVersionsTotal = 0,
  interviewTotal = 0,
  recentInterviews = [],
  performanceOverview = null,
}: {
  name: string | null;
  profileUnavailable: boolean;
  resumeTotal: number;
  recentResumes: Resume[];
  resumesUnavailable: boolean;
  analysisTotal: number;
  recentAnalyses: AnalysisSummaryItem[];
  analysesUnavailable: boolean;
  savedVersionsTotal?: number;
  interviewTotal?: number;
  recentInterviews?: InterviewSessionSummary[];
  performanceOverview?: PerformanceOverview | null;
}) {
  const [sampleOpen, setSampleOpen] = useState(false);
  const latestAnalysis = recentAnalyses[0] ?? null;
  const activeInterview =
    recentInterviews.find(
      (s) => s.status === "in_progress" || s.status === "paused" || s.status === "ready",
    ) ?? null;
  const completedInterviews = recentInterviews.filter((s) => s.status === "completed").length;

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Overview"
        title={name ? `Welcome back, ${name}` : "Your career workspace"}
        description="Upload your resume, review extracted sections, and prepare for target roles."
        actions={
          <>
            <Dialog open={sampleOpen} onOpenChange={setSampleOpen}>
              <DialogTrigger asChild>
                <Button variant="outline" size="md" leftIcon={<Eye className="size-4" />}>
                  View sample analysis
                </Button>
              </DialogTrigger>
              <DialogContent className="max-h-[85dvh] max-w-3xl overflow-y-auto">
                <DialogHeader>
                  <DialogTitle>Sample RoleFit Analysis Preview</DialogTitle>
                  <DialogDescription>
                    Fictional example data showing how RoleFit presents scores, requirement
                    coverage, and evidence-based suggestions.
                  </DialogDescription>
                </DialogHeader>
                <div className="mt-4">
                  <AnalysisResultView analysis={ILLUSTRATIVE_SAMPLE_ANALYSIS} isSample />
                </div>
              </DialogContent>
            </Dialog>

            <Link
              href="/analysis/new"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              <Plus className="size-4" aria-hidden="true" />
              <span>Analyze a new job</span>
            </Link>
          </>
        }
      />

      {profileUnavailable && (
        <ErrorState
          title="Profile temporarily unavailable"
          description="Reload the page to try again."
        />
      )}

      {resumesUnavailable && (
        <ErrorState
          tone="warning"
          title="Resume summary unavailable"
          description="Could not load your saved resumes right now. Try refreshing in a moment."
        />
      )}

      <section aria-label="Workspace summary" className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <FileText className="size-4 text-teal" aria-hidden="true" />
                <span>Resume summary</span>
              </CardTitle>
              <Badge tone={resumeTotal > 0 ? "teal" : "neutral"}>
                {resumesUnavailable ? "Unavailable" : `${resumeTotal} saved`}
              </Badge>
            </div>
            <CardDescription>
              {resumeTotal > 0
                ? `${savedVersionsTotal} saved optimized version(s) in Resume Builder.`
                : "Upload a PDF or DOCX resume to get started."}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-2 pt-0">
            <Link href="/builder" className="text-xs text-muted hover:underline">
              {savedVersionsTotal > 0 ? "Open Resume Builder" : "PDF & DOCX supported"}
            </Link>
            <Link href="/resumes" className="text-xs font-semibold text-navy hover:underline">
              {resumeTotal > 0 ? "Manage resumes →" : "Upload resume →"}
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <Briefcase className="size-4 text-teal" aria-hidden="true" />
                <span>Job analysis summary</span>
              </CardTitle>
              <Badge tone={analysisTotal > 0 ? "teal" : "neutral"}>
                {analysesUnavailable ? "Unavailable" : `${analysisTotal} completed`}
              </Badge>
            </div>
            <CardDescription>
              {latestAnalysis
                ? `Latest: ${latestAnalysis.role_title}${
                    latestAnalysis.overall_score !== null
                      ? ` (${latestAnalysis.overall_score.toFixed(1)}/100)`
                      : ""
                  }`
                : "Compare a confirmed candidate profile with a target job description."}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-2 pt-0">
            <span className="text-xs text-muted">
              {analysisTotal > 0 ? (
                <Link href="/analysis" className="hover:underline">
                  View history
                </Link>
              ) : (
                "Deterministic RoleFit Score"
              )}
            </span>
            <Link
              href={latestAnalysis ? `/analysis/${latestAnalysis.id}` : "/analysis/new"}
              className="text-xs font-semibold text-navy hover:underline"
            >
              {latestAnalysis ? "Latest results →" : "New analysis →"}
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <MessageSquareText className="size-4 text-teal" aria-hidden="true" />
                <span>Interview summary</span>
              </CardTitle>
              <Badge tone={interviewTotal > 0 ? "teal" : "neutral"}>
                {interviewTotal > 0 ? `${interviewTotal} started` : "Ready"}
              </Badge>
            </div>
            <CardDescription>
              {activeInterview
                ? `In progress: ${activeInterview.target_role} (${activeInterview.answered_count}/${activeInterview.primary_question_count})`
                : performanceOverview && performanceOverview.evaluated_interviews_count > 0
                  ? `${performanceOverview.evaluated_interviews_count} evaluated · Latest quality: ${performanceOverview.latest_report?.primary_answer_quality !== null && performanceOverview.latest_report?.primary_answer_quality !== undefined ? `${performanceOverview.latest_report.primary_answer_quality.toFixed(1)}%` : "Unavailable"}`
                  : performanceOverview && performanceOverview.failed_evaluations_count > 0
                    ? `${completedInterviews} completed · ${performanceOverview.failed_evaluations_count} failed evaluation (retry available)`
                    : interviewTotal > 0
                      ? `${completedInterviews} completed · Ready for AI evaluation.`
                      : "Practice tailored technical and behavioral mock interviews."}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-2 pt-0">
            <Link
              href={
                performanceOverview &&
                (performanceOverview.evaluated_interviews_count > 0 ||
                  performanceOverview.failed_evaluations_count > 0)
                  ? "/performance"
                  : "/interviews"
              }
              className="text-xs text-muted hover:underline"
            >
              {performanceOverview && performanceOverview.evaluated_interviews_count > 0
                ? "View performance"
                : performanceOverview && performanceOverview.failed_evaluations_count > 0
                  ? "Review performance"
                  : interviewTotal > 0
                    ? "View sessions"
                    : "Start interview"}
            </Link>
            <Link
              href={activeInterview ? `/interviews/${activeInterview.id}` : "/interviews/new"}
              className="text-xs font-semibold text-navy hover:underline"
            >
              {activeInterview ? "Continue →" : "New interview →"}
            </Link>
          </CardContent>
        </Card>
      </section>

      {/* Next steps + Recent resumes */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section aria-label="Next steps" className="space-y-4 lg:col-span-6">
          <SectionHeading
            title="Clear next steps"
            description="Follow these steps to prepare your first role comparison."
          />
          <div className="space-y-3">
            {nextSteps.map((item) => (
              <Card key={item.step}>
                <CardContent className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center">
                  <div className="flex items-start gap-3">
                    <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-navy/8 text-xs font-semibold text-navy">
                      {item.step}
                    </span>
                    <div>
                      <p className="text-sm font-semibold text-navy">{item.title}</p>
                      <p className="mt-0.5 text-xs leading-relaxed text-muted">
                        {item.description}
                      </p>
                    </div>
                  </div>
                  {item.href && item.cta ? (
                    <Link
                      href={item.href}
                      className={buttonClassName({
                        variant: "outline",
                        size: "sm",
                        className: "shrink-0 self-start sm:self-center",
                      })}
                    >
                      <span>{item.cta}</span>
                      <ArrowRight className="size-3.5" aria-hidden="true" />
                    </Link>
                  ) : (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setSampleOpen(true)}
                      className="shrink-0 self-start sm:self-center"
                    >
                      Open sample
                    </Button>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        <section aria-label="Recent resumes" className="space-y-4 lg:col-span-6">
          <SectionHeading
            title="Recent resumes"
            description="Your latest uploaded documents."
            action={
              <Link
                href="/resumes"
                className={buttonClassName({ variant: "outline", size: "sm" })}
              >
                <Upload className="size-3.5" aria-hidden="true" />
                <span>Upload resume</span>
              </Link>
            }
          />

          {recentResumes.length === 0 ? (
            <EmptyState
              icon={<FileText className="size-5" />}
              title="No resumes uploaded yet"
              description="Upload a PDF or DOCX resume to view extracted sections and prepare for job analysis."
              action={
                <Link
                  href="/resumes"
                  className={buttonClassName({ variant: "secondary", size: "sm" })}
                >
                  <Upload className="size-4" aria-hidden="true" />
                  <span>Upload resume</span>
                </Link>
              }
            />
          ) : (
            <div className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
              {recentResumes.map((resume) => {
                const ext = formatResumeExtension(resume.content_type, resume.original_filename);
                const usable = isResumeSelectable(resume);

                return (
                  <div
                    key={resume.id}
                    className="flex flex-col justify-between gap-2.5 p-4 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          href={`/resumes/${resume.id}`}
                          className="truncate text-sm font-semibold text-navy hover:underline"
                        >
                          {resume.display_name}
                        </Link>
                        <Badge tone="teal">{ext}</Badge>
                        <ResumeStatusBadge status={resume.processing_status} />
                      </div>
                      <p className="mt-1 truncate text-xs text-muted">
                        {resume.original_filename} · {formatResumeFileSize(resume.file_size)}
                      </p>
                    </div>

                    {usable && (
                      <Link
                        href={`/analysis/new?resumeId=${encodeURIComponent(resume.id)}`}
                        className={buttonClassName({
                          variant: "outline",
                          size: "sm",
                          className: "shrink-0 self-start sm:self-center",
                        })}
                      >
                        <span>Analyze</span>
                        <ArrowRight className="size-3.5" aria-hidden="true" />
                      </Link>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
