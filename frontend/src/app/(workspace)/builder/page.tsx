"use client";

import { ArrowRight, Eye, FileText, Info, Layers, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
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
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  deleteResumeVersion,
  formatOptimizationError,
  getResumeVersion,
  listOptimizationSessions,
  listResumeVersions,
  type OptimizationSessionSummary,
  type ResumeVersion,
  type ResumeVersionSummary,
} from "@/services/optimizations";

export default function ResumeBuilderPage() {
  const [versions, setVersions] = useState<ResumeVersionSummary[]>([]);
  const [sessions, setSessions] = useState<OptimizationSessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [selectedVersion, setSelectedVersion] = useState<ResumeVersion | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<ResumeVersionSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const [verRes, sessRes] = await Promise.all([
        listResumeVersions(token, { limit: 25, offset: 0 }),
        listOptimizationSessions(token, { limit: 15, offset: 0 }),
      ]);
      setVersions(verRes.items);
      setSessions(sessRes.items);
    } catch (error) {
      setLoadError(formatOptimizationError(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          listResumeVersions(token, { limit: 25, offset: 0 }),
          listOptimizationSessions(token, { limit: 15, offset: 0 }),
        ]),
      )
      .then(([verRes, sessRes]) => {
        if (!cancelled) {
          setVersions(verRes.items);
          setSessions(sessRes.items);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(formatOptimizationError(error));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleInspectVersion(versionId: string) {
    setLoadingDetail(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const detail = await getResumeVersion(token, versionId);
      setSelectedVersion(detail);
    } catch (error) {
      setActionError(formatOptimizationError(error));
    } finally {
      setLoadingDetail(false);
    }
  }

  async function handleDeleteVersion() {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      await deleteResumeVersion(token, deleteTarget.id);
      setVersions((prev) => prev.filter((v) => v.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (error) {
      setActionError(formatOptimizationError(error));
    } finally {
      setDeleting(false);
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

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Resume Builder & Versions"
        title="Optimized Resume Versions"
        description="Review saved evidence-linked resume drafts and active optimization sessions. Original uploaded files remain unchanged."
        actions={
          <Link href="/analysis" className={buttonClassName({ variant: "primary", size: "sm" })}>
            <span>Start from Job Analysis</span>
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        }
      />

      <div className="flex items-start gap-2.5 rounded-lg border border-line bg-canvas p-3.5 text-xs text-muted">
        <Info className="mt-0.5 size-4 shrink-0 text-navy" aria-hidden="true" />
        <p>
          Open any saved resume version in the <span className="font-semibold text-navy">Resume Builder</span> to
          choose an ATS-friendly template, customize formatting, preview the rendered PDF, and
          download PDF or editable DOCX files.
        </p>
      </div>

      {loadError && (
        <ErrorState
          title="Unable to load resume versions"
          description={loadError}
          action={
            <Button variant="outline" size="sm" onClick={() => void loadData()}>
              Retry
            </Button>
          }
        />
      )}
      {actionError && <ErrorState title="Action failed" description={actionError} />}

      {/* Saved Resume Versions */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-navy">
          Saved Resume Versions ({versions.length})
        </h2>
        {versions.length === 0 ? (
          <EmptyState
            icon={<Layers className="size-6" />}
            title="No saved resume versions yet"
            description="Open any completed job analysis and choose Optimize resume to review evidence-linked improvements and save a tailored draft."
            action={
              <Link
                href="/analysis"
                className={buttonClassName({ variant: "primary", size: "md" })}
              >
                View Job Analyses
              </Link>
            }
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {versions.map((ver) => (
              <Card key={ver.id}>
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{ver.version_name}</CardTitle>
                      <CardDescription>
                        Version #{ver.version_number} ·{" "}
                        {ver.target_role
                          ? `${ver.target_role}${ver.company_name ? ` (${ver.company_name})` : ""}`
                          : "Tailored draft"}
                      </CardDescription>
                    </div>
                    {ver.overall_score !== null && (
                      <Badge tone="teal">{ver.overall_score.toFixed(1)}% score</Badge>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <p className="text-muted">
                    Source resume: <span className="text-ink">{ver.resume_display_name ?? "Resume"}</span>{" "}
                    · {ver.accepted_count} applied change(s) · Saved{" "}
                    {new Date(ver.created_at).toLocaleDateString("en-US", {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </p>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/builder/${ver.id}`}
                      className={buttonClassName({ variant: "primary", size: "sm" })}
                    >
                      <Layers className="size-3.5" aria-hidden="true" />
                      <span>Open Builder</span>
                    </Link>
                    <Button
                      variant="outline"
                      size="sm"
                      loading={loadingDetail}
                      onClick={() => void handleInspectVersion(ver.id)}
                      leftIcon={<Eye className="size-3.5" />}
                    >
                      Quick view
                    </Button>
                    {ver.optimization_session_id && (
                      <Link
                        href={`/optimization/${ver.optimization_session_id}`}
                        className={buttonClassName({ variant: "ghost", size: "sm" })}
                      >
                        Open session
                      </Link>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setDeleteTarget(ver)}
                      leftIcon={<Trash2 className="size-3.5 text-danger" />}
                    >
                      Delete
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </section>

      {/* Active Optimization Sessions */}
      {sessions.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-navy">
            Optimization Sessions ({sessions.length})
          </h2>
          <div className="grid gap-3 md:grid-cols-2">
            {sessions.map((sess) => (
              <Card key={sess.id}>
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-sm">{sess.target_role}</CardTitle>
                      <CardDescription>
                        {sess.company_name ? `${sess.company_name} · ` : ""}
                        {sess.resume_display_name}
                      </CardDescription>
                    </div>
                    <Badge tone={sess.review_status === "saved" ? "success" : "warning"}>
                      {sess.review_status.replace(/_/g, " ")}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="flex items-center justify-between gap-2 text-xs text-muted">
                  <span>
                    {sess.accepted_count}/{sess.recommendation_count} applied · rev {sess.revision}
                  </span>
                  <Link
                    href={`/optimization/${sess.id}`}
                    className="font-semibold text-navy hover:underline"
                  >
                    Continue review →
                  </Link>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      )}

      {/* Version Detail Dialog */}
      <Dialog open={!!selectedVersion} onOpenChange={(o) => !o && setSelectedVersion(null)}>
        <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
          {selectedVersion && (
            <>
              <DialogHeader>
                <DialogTitle>{selectedVersion.version_name}</DialogTitle>
                <DialogDescription>
                  Version #{selectedVersion.version_number} · Structured canonical snapshot (PDF/DOCX
                  export activates in Milestone 7).
                </DialogDescription>
              </DialogHeader>
              <div className="space-y-4 py-2 text-xs">
                {selectedVersion.document_data.professional_summary && (
                  <div>
                    <p className="font-semibold text-navy uppercase">Professional Summary</p>
                    <p className="mt-1 text-ink">
                      {selectedVersion.document_data.professional_summary}
                    </p>
                  </div>
                )}
                {selectedVersion.document_data.technical_skills.length > 0 && (
                  <div>
                    <p className="font-semibold text-navy uppercase">Technical Skills</p>
                    <p className="mt-1 text-ink">
                      {selectedVersion.document_data.technical_skills.map((s) => s.name).join(", ")}
                    </p>
                  </div>
                )}
                {selectedVersion.document_data.work_experience.length > 0 && (
                  <div className="space-y-2">
                    <p className="font-semibold text-navy uppercase">Work Experience</p>
                    {selectedVersion.document_data.work_experience.map((exp) => (
                      <div key={exp.id} className="rounded border border-line bg-canvas p-2.5">
                        <p className="font-semibold text-navy">
                          {exp.job_title} · {exp.organization}
                        </p>
                        {exp.responsibilities.length > 0 && (
                          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-ink">
                            {exp.responsibilities.map((r, i) => (
                              <li key={i}>{r}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                    ))}
                  </div>
                )}
                {selectedVersion.document_data.projects.length > 0 && (
                  <div className="space-y-2">
                    <p className="font-semibold text-navy uppercase">Projects</p>
                    {selectedVersion.document_data.projects.map((p) => (
                      <div key={p.id} className="rounded border border-line bg-canvas p-2.5">
                        <p className="font-semibold text-navy">{p.title}</p>
                        {p.description && <p className="mt-1 text-ink">{p.description}</p>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <DialogFooter>
                <Link
                  href={`/builder/${selectedVersion.id}`}
                  className={buttonClassName({ variant: "outline", size: "sm" })}
                >
                  <FileText className="size-3.5" aria-hidden="true" />
                  <span>Open in Builder & Export</span>
                </Link>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => setSelectedVersion(null)}
                >
                  Close
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation */}
      <Dialog open={!!deleteTarget} onOpenChange={(o) => !deleting && !o && setDeleteTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete saved version?</DialogTitle>
            <DialogDescription>
              This permanently removes{" "}
              <span className="font-semibold text-ink">{deleteTarget?.version_name}</span>. Your
              original uploaded resume and job analysis remain intact.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              size="md"
              disabled={deleting}
              onClick={() => setDeleteTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="md"
              loading={deleting}
              onClick={() => void handleDeleteVersion()}
            >
              Delete version
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
