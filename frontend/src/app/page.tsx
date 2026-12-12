import {
  ArrowRight,
  CheckCircle2,
  FileSearch,
  FileText,
  Layers,
  MessageSquareText,
  ShieldCheck,
  Target,
} from "lucide-react";
import Link from "next/link";
import { LandingFooter } from "@/components/marketing/landing-footer";
import { LandingHeader } from "@/components/marketing/landing-header";
import { Badge } from "@/components/ui/badge";
import { buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ProgressBar } from "@/components/ui/progress-indicator";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { ILLUSTRATIVE_SAMPLE_ANALYSIS } from "@/features/analysis/sample-analysis";

const workflowSteps = [
  {
    step: "01",
    title: "Upload your resume.",
    description:
      "Start with your existing PDF or DOCX resume. Your original document is preserved intact.",
    icon: FileText,
  },
  {
    step: "02",
    title: "Add your target job.",
    description:
      "Paste the job description and role title you are applying for so RoleFit can extract real requirements.",
    icon: Target,
  },
  {
    step: "03",
    title: "Understand your fit.",
    description:
      "See where your skills match, where genuine experience is underrepresented, and what is missing.",
    icon: FileSearch,
  },
  {
    step: "04",
    title: "Optimize your resume.",
    description:
      "Review evidence-linked wording improvements that highlight your actual work—never invented claims.",
    icon: Layers,
  },
  {
    step: "05",
    title: "Prepare for your interview.",
    description:
      "Practice role-specific questions tailored to the job requirements and review structured performance feedback.",
    icon: MessageSquareText,
  },
];

const features = [
  {
    title: "Explainable fit breakdown",
    description:
      "Inspect skills, experience, keyword alignment, and ATS readability separately instead of guessing from an opaque number.",
  },
  {
    title: "Honest gap classification",
    description:
      "RoleFit separates skills you lack from skills you already have but forgot to surface clearly in your resume.",
  },
  {
    title: "Candidate-owned revisions",
    description:
      "Every suggested edit links back to your source resume. You review, edit, and approve changes before exporting.",
  },
  {
    title: "Interview prep & performance feedback",
    description:
      "Turn the exact requirements and gaps from your target role into structured practice questions and rubric-based feedback.",
  },
];

export default function HomePage() {
  const sample = ILLUSTRATIVE_SAMPLE_ANALYSIS;

  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <LandingHeader />

      <main className="flex-1">
        {/* Hero */}
        <section className="border-b border-line bg-surface">
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-4 py-14 sm:px-6 sm:py-18 lg:grid-cols-12 lg:gap-12 lg:px-8">
            <div className="lg:col-span-6">
              <Badge tone="teal">Align. Optimize. Prepare.</Badge>
              <h1 className="mt-4 text-3xl font-semibold tracking-tight text-navy sm:text-5xl sm:leading-[1.12]">
                Make your resume fit the role.
              </h1>
              <p className="mt-4 max-w-xl text-base leading-relaxed text-muted sm:text-lg">
                Understand how your experience matches a job, improve your resume, and prepare for
                interviews with personalized guidance.
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <Link
                  href="/analysis/new"
                  className={buttonClassName({ variant: "primary", size: "lg" })}
                >
                  <span>Analyze my resume</span>
                  <ArrowRight className="size-4" aria-hidden="true" />
                </Link>
                <a
                  href="#how-it-works"
                  className={buttonClassName({ variant: "outline", size: "lg" })}
                >
                  See how it works
                </a>
              </div>

              <div className="mt-6 flex items-start gap-2.5 text-xs leading-relaxed text-muted">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-teal" aria-hidden="true" />
                <p>
                  Built for job seekers, students, and fresh graduates. RoleFit helps you present
                  your genuine experience clearly and never fabricates qualifications.
                </p>
              </div>
            </div>

            {/* Realistic Product Preview */}
            <div className="lg:col-span-6">
              <div
                aria-label="Illustrative RoleFit analysis interface preview"
                className="rounded-xl border border-line bg-canvas p-4 shadow-sm sm:p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                  <div>
                    <p className="text-xs font-semibold tracking-wide text-navy">
                      RoleFit Analysis Preview
                    </p>
                    <p className="text-xs text-muted">
                      {sample.targetRole} · {sample.companyName}
                    </p>
                  </div>
                  <Badge tone="warning">Illustrative Example</Badge>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="min-w-0 rounded-lg border border-line bg-surface p-3.5 sm:col-span-1">
                    <p className="text-xs font-medium text-muted">Sample RoleFit Score</p>
                    <p className="mt-1 text-3xl font-semibold tracking-tight text-navy">
                      {sample.overallScore}
                      <span className="text-sm font-normal text-muted"> / 100</span>
                    </p>
                    <p className="mt-1 break-all text-[11px] text-muted">
                      Example candidate: {sample.resumeLabel}
                    </p>
                  </div>

                  <div className="space-y-2.5 rounded-lg border border-line bg-surface p-3.5 sm:col-span-2">
                    {sample.metrics.slice(0, 3).map((metric) => (
                      <ProgressBar
                        key={metric.key}
                        value={metric.score}
                        label={metric.label}
                        tone={metric.score >= 80 ? "success" : "teal"}
                        showValue
                      />
                    ))}
                  </div>
                </div>

                <div className="mt-3 rounded-lg border border-line bg-surface p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-navy">Sample requirement check</p>
                    <div className="flex flex-wrap gap-1.5">
                      <StatusIndicator tone="success" label="1 matched" />
                      <StatusIndicator tone="warning" label="1 underrepresented" />
                    </div>
                  </div>
                  <ul className="mt-2.5 space-y-2">
                    {sample.requirements.slice(0, 2).map((req) => (
                      <li
                        key={req.id}
                        className="flex items-start gap-2 rounded-md bg-canvas px-2.5 py-2 text-xs"
                      >
                        <CheckCircle2
                          className={`mt-0.5 size-3.5 shrink-0 ${
                            req.category === "matched" ? "text-success" : "text-warning"
                          }`}
                          aria-hidden="true"
                        />
                        <div className="min-w-0">
                          <p className="font-medium text-ink">{req.requirement}</p>
                          {req.candidateEvidence && (
                            <p className="mt-0.5 text-[11px] text-muted">{req.candidateEvidence}</p>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-16 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold tracking-wide text-teal uppercase">How it works</p>
            <h2 className="mt-1.5 text-2xl font-semibold tracking-tight text-navy sm:text-3xl">
              Five focused steps from resume to interview readiness
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-muted sm:text-base">
              RoleFit organizes your job application prep into clear, transparent stages.
            </p>
          </div>

          <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {workflowSteps.map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.step} className="flex flex-col justify-between">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between">
                      <span className="flex size-9 items-center justify-center rounded-lg border border-line bg-canvas text-navy">
                        <Icon className="size-4" aria-hidden="true" />
                      </span>
                      <span className="text-xs font-semibold text-teal">{item.step}</span>
                    </div>
                    <CardTitle className="mt-3 text-base">{item.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm leading-relaxed text-muted">{item.description}</p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Features & Integrity */}
        <section id="features" className="border-t border-line bg-surface">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-16 lg:px-8">
            <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
              <div className="lg:col-span-5">
                <p className="text-xs font-semibold tracking-wide text-teal uppercase">
                  Built on evidence
                </p>
                <h2 className="mt-1.5 text-2xl font-semibold tracking-tight text-navy sm:text-3xl">
                  Honest guidance that respects your actual experience
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-muted sm:text-base">
                  Many tools rewrite resumes with generic buzzwords or invented achievements. RoleFit
                  is designed to help you communicate what you have genuinely built, learned, and
                  delivered—without fabricating skills, metrics, or credentials.
                </p>
                <div className="mt-5 rounded-xl border border-line bg-canvas p-4 text-xs leading-relaxed text-muted">
                  RoleFit provides structured analysis and interview practice to support your
                  preparation. No tool can guarantee interviews or ATS outcomes, and you remain in
                  control of every word on your resume.
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-7">
                {features.map((feature) => (
                  <Card key={feature.title} className="bg-canvas/50">
                    <CardHeader className="pb-2">
                      <CardTitle className="text-base">{feature.title}</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="text-sm leading-relaxed text-muted">{feature.description}</p>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Closing CTA */}
        <section className="border-t border-line bg-canvas">
          <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 py-12 sm:flex-row sm:items-center sm:px-6 lg:px-8">
            <div>
              <h2 className="text-xl font-semibold tracking-tight text-navy sm:text-2xl">
                Ready to evaluate your next target role?
              </h2>
              <p className="mt-1 text-sm text-muted">
                Sign in to open your career workspace or start a new job analysis.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Link
                href="/analysis/new"
                className={buttonClassName({ variant: "primary", size: "md" })}
              >
                Analyze my resume
              </Link>
              <Link
                href="/dashboard"
                className={buttonClassName({ variant: "outline", size: "md" })}
              >
                Open workspace
              </Link>
            </div>
          </div>
        </section>
      </main>

      <LandingFooter />
    </div>
  );
}
