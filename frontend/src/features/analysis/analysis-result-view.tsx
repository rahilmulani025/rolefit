import { AlertTriangle, CheckCircle2, FileCheck2, Info, MinusCircle } from "lucide-react";
import type {
  AlignmentMetric,
  EvidenceRecommendation,
  RequirementCategory,
  RequirementItem,
  RoleFitAnalysisResult,
} from "@/features/analysis/types";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ProgressBar } from "@/components/ui/progress-indicator";
import { StatusIndicator } from "@/components/ui/status-indicator";

function getScoreTone(score: number): "success" | "teal" | "warning" {
  if (score >= 80) return "success";
  if (score >= 65) return "teal";
  return "warning";
}

function getRequirementMeta(category: RequirementCategory) {
  switch (category) {
    case "matched":
      return {
        label: "Matched",
        badgeTone: "success" as const,
        icon: CheckCircle2,
        iconClass: "text-success",
      };
    case "underrepresented":
      return {
        label: "Underrepresented",
        badgeTone: "warning" as const,
        icon: AlertTriangle,
        iconClass: "text-warning",
      };
    case "missing":
      return {
        label: "Missing evidence",
        badgeTone: "neutral" as const,
        icon: MinusCircle,
        iconClass: "text-muted",
      };
  }
}

export function OverallScoreCard({
  score,
  targetRole,
  companyName,
  resumeLabel,
  isSample = false,
}: {
  score: number;
  targetRole: string;
  companyName?: string;
  resumeLabel: string;
  isSample?: boolean;
}) {
  return (
    <Card className="border-t-4 border-t-teal">
      <CardHeader className="pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold tracking-wide text-teal uppercase">
                RoleFit Score
              </span>
              {isSample && <Badge tone="warning">Illustrative example</Badge>}
            </div>
            <CardTitle className="mt-1 text-xl">{targetRole}</CardTitle>
            <CardDescription>
              {companyName ? `${companyName} · ` : ""}
              Compared against {resumeLabel}
            </CardDescription>
          </div>
          <div className="flex items-baseline gap-1 rounded-xl border border-line bg-canvas px-4 py-3">
            <span className="text-3xl font-semibold tracking-tight text-navy">{score}</span>
            <span className="text-sm font-medium text-muted">/ 100</span>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <ProgressBar
          value={score}
          label="Overall role alignment"
          tone={getScoreTone(score)}
          showValue
        />
      </CardContent>
    </Card>
  );
}

export function AlignmentBreakdownGrid({ metrics }: { metrics: AlignmentMetric[] }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      {metrics.map((metric) => (
        <Card key={metric.key}>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-sm">{metric.label}</CardTitle>
              <span className="text-sm font-semibold text-navy">{metric.score}%</span>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <ProgressBar
              value={metric.score}
              label={metric.label}
              tone={getScoreTone(metric.score)}
            />
            <p className="text-xs leading-relaxed text-muted">{metric.summary}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function RequirementCoverageList({ requirements }: { requirements: RequirementItem[] }) {
  const counts = {
    matched: requirements.filter((r) => r.category === "matched").length,
    underrepresented: requirements.filter((r) => r.category === "underrepresented").length,
    missing: requirements.filter((r) => r.category === "missing").length,
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>Requirement coverage</CardTitle>
            <CardDescription>
              Distinguishes matched skills, underrepresented evidence, and missing requirements.
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            <StatusIndicator tone="success" label={`${counts.matched} matched`} />
            <StatusIndicator tone="warning" label={`${counts.underrepresented} underrepresented`} />
            <StatusIndicator tone="neutral" label={`${counts.missing} missing`} />
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {requirements.map((item) => {
          const meta = getRequirementMeta(item.category);
          const Icon = meta.icon;
          return (
            <div
              key={item.id}
              className="rounded-lg border border-line bg-canvas/70 p-3.5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-start gap-2.5">
                  <Icon className={`mt-0.5 size-4 shrink-0 ${meta.iconClass}`} aria-hidden="true" />
                  <p className="text-sm font-medium text-navy">{item.requirement}</p>
                </div>
                <Badge tone={meta.badgeTone}>{meta.label}</Badge>
              </div>
              <p className="mt-2 pl-6.5 text-xs text-muted">{item.sourceExcerpt}</p>
              {item.candidateEvidence && (
                <p className="mt-1 pl-6.5 text-xs font-medium text-ink">
                  Evidence: {item.candidateEvidence}
                </p>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}

export function EvidenceRecommendationsList({
  recommendations,
}: {
  recommendations: EvidenceRecommendation[];
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Evidence-based recommendations</CardTitle>
        <CardDescription>
          Suggestions grounded in your existing resume—RoleFit never fabricates qualifications.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {recommendations.map((rec) => (
          <div key={rec.id} className="rounded-lg border border-line bg-surface p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileCheck2 className="size-4 text-teal" aria-hidden="true" />
                <p className="text-sm font-semibold text-navy">{rec.title}</p>
              </div>
              <Badge tone={rec.priority === "high" ? "teal" : "neutral"}>
                {rec.priority === "high" ? "High impact" : "Suggested"}
              </Badge>
            </div>
            <p className="mt-1.5 text-sm leading-relaxed text-muted">{rec.rationale}</p>
            <p className="mt-2 text-xs text-muted">
              Grounded in: <span className="font-medium text-ink">{rec.evidenceSource}</span>
            </p>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

export function AnalysisResultView({
  analysis,
  isSample = false,
}: {
  analysis: RoleFitAnalysisResult;
  isSample?: boolean;
}) {
  return (
    <div className="space-y-5">
      {isSample && (
        <div
          role="note"
          className="flex items-start gap-2.5 rounded-xl border border-warning/30 bg-warning-soft/60 px-4 py-3 text-xs leading-relaxed text-ink"
        >
          <Info className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
          <p>
            <strong className="font-semibold">Illustrative sample preview:</strong> The scores and
            candidate evidence below are example data to show how RoleFit presents results. Real
            job-description scoring will be connected in Milestone 5.
          </p>
        </div>
      )}

      <OverallScoreCard
        score={analysis.overallScore}
        targetRole={analysis.targetRole}
        companyName={analysis.companyName}
        resumeLabel={analysis.resumeLabel}
        isSample={isSample}
      />

      <AlignmentBreakdownGrid metrics={analysis.metrics} />
      <RequirementCoverageList requirements={analysis.requirements} />
      <EvidenceRecommendationsList recommendations={analysis.recommendations} />
    </div>
  );
}
