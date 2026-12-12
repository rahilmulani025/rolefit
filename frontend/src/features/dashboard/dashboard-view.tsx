"use client";

import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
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
import { PageHeader } from "@/components/ui/page-header";
import { SectionHeading } from "@/components/ui/section-heading";
import { ErrorState } from "@/components/ui/error-state";
import { AnalysisResultView } from "@/features/analysis/analysis-result-view";
import { ILLUSTRATIVE_SAMPLE_ANALYSIS } from "@/features/analysis/sample-analysis";

const nextSteps = [
  {
    step: "1",
    title: "Upload your resume",
    description: "Select a PDF or DOCX resume to inspect file validation and workspace layout.",
    href: "/resumes",
    cta: "Open My Resumes",
  },
  {
    step: "2",
    title: "Enter a target job",
    description: "Walk through the 4-step job analysis setup with a role title and description.",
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

export function DashboardView({ name, profileUnavailable }: { name: string | null; profileUnavailable: boolean }) {
  const [sampleOpen, setSampleOpen] = useState(false);

  return (
      <div className="space-y-8">
        <PageHeader
          eyebrow="Overview"
          title={name ? `Welcome back, ${name}` : "Your career workspace"}
          description="Start by uploading your resume and choosing a role you want to apply for."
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
          <ErrorState title="Profile temporarily unavailable" description="Reload the page to try again." />
        )}

        <section aria-label="Workspace summary" className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2 text-sm">
                  <FileText className="size-4 text-teal" aria-hidden="true" />
                  <span>Resume summary</span>
                </CardTitle>
                <Badge tone="neutral">Planned</Badge>
              </div>
              <CardDescription>Saved resumes will appear once uploads are available.</CardDescription>
            </CardHeader>
            <CardContent className="flex items-center justify-between gap-2 pt-0">
              <span className="text-xs text-muted">PDF & DOCX supported</span>
              <Link
                href="/resumes"
                className="text-xs font-semibold text-navy hover:underline"
              >
                Upload resume →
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
                <Badge tone="neutral">Planned</Badge>
              </div>
              <CardDescription>Analysis history will appear once scoring is available.</CardDescription>
            </CardHeader>
            <CardContent className="flex items-center justify-between gap-2 pt-0">
              <span className="text-xs text-muted">Scoring activates in M5</span>
              <Link
                href="/analysis/new"
                className="text-xs font-semibold text-navy hover:underline"
              >
                New analysis →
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
                <Badge tone="neutral">Planned</Badge>
              </div>
              <CardDescription>Practice history will appear once interviews are available.</CardDescription>
            </CardHeader>
            <CardContent className="flex items-center justify-between gap-2 pt-0">
              <span className="text-xs text-muted">Practice activates in M8</span>
              <Link
                href="/interviews"
                className="text-xs font-semibold text-navy hover:underline"
              >
                View module →
              </Link>
            </CardContent>
          </Card>
        </section>

        {/* Next steps + Recent activity */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <section aria-label="Next steps" className="space-y-4 lg:col-span-7">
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

          <section aria-label="Recent activity" className="space-y-4 lg:col-span-5">
            <SectionHeading
              title="Recent activity"
              description="Your real workspace history will appear here."
            />
            <EmptyState
              icon={<CheckCircle2 className="size-5" />}
              title="No activity recorded yet"
              description="Once you upload a resume and run a job analysis, your latest versions and practice sessions will be listed here."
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
          </section>
        </div>
      </div>
  );
}
