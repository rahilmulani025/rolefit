"use client";

import {
  ArrowLeft,
  ArrowRight,
  Download,
  Eye,
  FileText,
  Pencil,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { DeleteResumeDialog, RenameResumeDialog } from "@/features/resumes/resume-dialogs";
import { ResumeExtractionViewer } from "@/features/resumes/resume-extraction-viewer";
import { ResumeStatusBadge } from "@/features/resumes/resume-status-badge";
import { CandidateProfileCard } from "@/features/candidate-profiles/candidate-profile-card";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatResumeError,
  formatResumeExtension,
  formatResumeFileSize,
  getResume,
  getResumeDownload,
  getResumeExtraction,
  isExtractionUsableForAnalysis,
  isResumeSelectable,
  type Resume,
  type ResumeExtraction,
} from "@/services/resumes";

export default function ResumeDetailPage() {
  const params = useParams<{ resumeId: string }>();
  const router = useRouter();
  const resumeId = params?.resumeId ?? "";

  const [resume, setResume] = useState<Resume | null>(null);
  const [extraction, setExtraction] = useState<ResumeExtraction | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const [pdfPreviewUrl, setPdfPreviewUrl] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  const [renameOpen, setRenameOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const loadDetails = useCallback(async () => {
    if (!resumeId) return;
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const [resumeData, extractionData] = await Promise.all([
        getResume(token, resumeId),
        getResumeExtraction(token, resumeId),
      ]);
      setResume(resumeData);
      setExtraction(extractionData);
    } catch (error) {
      setLoadError(formatResumeError(error));
    } finally {
      setLoading(false);
    }
  }, [resumeId]);

  useEffect(() => {
    if (!resumeId) return;
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          getResume(token, resumeId, controller.signal),
          getResumeExtraction(token, resumeId, controller.signal),
        ]),
      )
      .then(([resumeData, extractionData]) => {
        if (controller.signal.aborted) return;
        setResume(resumeData);
        setExtraction(extractionData);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setLoadError(formatResumeError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [resumeId]);

  async function handleDownloadOriginal() {
    if (!resume || downloading) return;
    setActionError(null);
    setDownloading(true);
    try {
      const token = await getClientAccessToken();
      const dl = await getResumeDownload(token, resume.id);
      window.open(dl.signed_url, "_blank", "noopener,noreferrer");
    } catch (error) {
      setActionError(formatResumeError(error));
    } finally {
      setDownloading(false);
    }
  }

  async function handleTogglePdfPreview() {
    if (!resume) return;
    if (pdfPreviewUrl) {
      setPdfPreviewUrl(null);
      return;
    }
    setActionError(null);
    setLoadingPreview(true);
    try {
      const token = await getClientAccessToken();
      const dl = await getResumeDownload(token, resume.id);
      setPdfPreviewUrl(dl.signed_url);
    } catch (error) {
      setActionError(formatResumeError(error));
    } finally {
      setLoadingPreview(false);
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

  if (loadError || !resume) {
    return (
      <div className="space-y-6">
        <Link
          href="/resumes"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to My Resumes</span>
        </Link>
        <ErrorState
          title="Could not load resume"
          description={loadError ?? "This resume could not be found."}
          action={
            <Button variant="outline" size="sm" onClick={() => void loadDetails()}>
              Try again
            </Button>
          }
        />
      </div>
    );
  }

  const ext = formatResumeExtension(resume.content_type, resume.original_filename);
  const usableForAnalysis =
    isResumeSelectable(resume) && (!extraction || isExtractionUsableForAnalysis(extraction));

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/resumes"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to My Resumes</span>
        </Link>
      </div>

      <PageHeader
        eyebrow="Resume Details"
        title={resume.display_name}
        description={`${resume.original_filename} · ${formatResumeFileSize(resume.file_size)}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              loading={downloading}
              onClick={() => void handleDownloadOriginal()}
              leftIcon={<Download className="size-4" />}
            >
              Download original
            </Button>
            {ext === "PDF" && (
              <Button
                variant="outline"
                size="sm"
                loading={loadingPreview}
                onClick={() => void handleTogglePdfPreview()}
                leftIcon={<Eye className="size-4" />}
              >
                {pdfPreviewUrl ? "Hide PDF preview" : "Preview original PDF"}
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={() => setRenameOpen(true)}
              leftIcon={<Pencil className="size-4" />}
            >
              Rename
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setDeleteOpen(true)}
              leftIcon={<Trash2 className="size-4 text-danger" />}
            >
              Delete
            </Button>
            {usableForAnalysis ? (
              <Link
                href={`/analysis/new?resumeId=${encodeURIComponent(resume.id)}`}
                className={buttonClassName({ variant: "primary", size: "sm" })}
              >
                <span>Use for job analysis</span>
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            ) : (
              <Button variant="primary" size="sm" disabled>
                Not ready for analysis
              </Button>
            )}
          </div>
        }
      />

      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="teal">{ext}</Badge>
        <ResumeStatusBadge status={resume.processing_status} />
        <span className="text-xs text-muted">
          SHA-256: <code className="font-mono">{resume.checksum.slice(0, 12)}…</code>
        </span>
      </div>

      {actionError && <ErrorState title="Action failed" description={actionError} />}

      {pdfPreviewUrl && ext === "PDF" && (
        <Card>
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <FileText className="size-4 text-teal" aria-hidden="true" />
                  <span>Original PDF preview</span>
                </CardTitle>
                <CardDescription>
                  Loaded from a short-lived private signed URL (expires in 2 minutes).
                </CardDescription>
              </div>
              <a
                href={pdfPreviewUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs font-semibold text-navy underline underline-offset-4 hover:no-underline"
              >
                Open in new tab
              </a>
            </div>
          </CardHeader>
          <CardContent>
            <iframe
              title={`Original PDF preview for ${resume.display_name}`}
              src={pdfPreviewUrl}
              className="h-[34rem] w-full rounded-lg border border-line bg-canvas"
            />
          </CardContent>
        </Card>
      )}

      {extraction && <ResumeExtractionViewer extraction={extraction} />}

      <CandidateProfileCard resumeId={resume.id} usableForAI={usableForAnalysis} />

      <RenameResumeDialog
        resume={resume}
        open={renameOpen}
        onOpenChange={setRenameOpen}
        onRenamed={(updated) => setResume(updated)}
      />

      <DeleteResumeDialog
        resume={resume}
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        onDeleted={() => router.replace("/resumes")}
      />
    </div>
  );
}
