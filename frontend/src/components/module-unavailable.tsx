import Link from "next/link";
import type { ReactNode } from "react";
import { buttonClassName } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { StatusIndicator } from "@/components/ui/status-indicator";

export function ModuleUnavailable({
  eyebrow,
  title,
  description,
  milestoneLabel,
  plannedCapabilities,
  icon,
}: {
  eyebrow: string;
  title: string;
  description: string;
  milestoneLabel: string;
  plannedCapabilities: string[];
  icon: ReactNode;
}) {
  return (
      <div className="space-y-6">
        <PageHeader
          eyebrow={eyebrow}
          title={title}
          description={description}
          actions={<StatusIndicator tone="neutral" label={`Planned for ${milestoneLabel}`} />}
        />

        <Card>
          <CardContent className="flex flex-col items-start gap-5 p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
            <div className="max-w-xl space-y-3">
              <div className="flex size-11 items-center justify-center rounded-lg border border-line bg-surface-subtle text-navy">
                {icon}
              </div>
              <h2 className="text-lg font-semibold text-navy">
                This module is not available yet
              </h2>
              <p className="text-sm leading-relaxed text-muted">
                Milestone 1 focuses on the visual foundation and navigation structure. Rather than
                displaying simulated data, this workspace will activate once{" "}
                <strong className="font-semibold text-ink">{milestoneLabel}</strong> backend
                services are implemented.
              </p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
                {plannedCapabilities.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="flex shrink-0 flex-wrap gap-2.5">
              <Link
                href="/dashboard"
                className={buttonClassName({ variant: "outline", size: "md" })}
              >
                Back to Overview
              </Link>
              <Link
                href="/analysis/new"
                className={buttonClassName({ variant: "primary", size: "md" })}
              >
                New job analysis
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
  );
}
