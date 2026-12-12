"use client";

import { ArrowRight, CheckCircle2, FileText, Plus, RefreshCw, Upload } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { SectionHeading } from "@/components/ui/section-heading";
import { SkeletonCard } from "@/components/ui/skeleton";
import { DeleteResumeDialog, RenameResumeDialog } from "@/features/resumes/resume-dialogs";
import { ResumeList } from "@/features/resumes/resume-list";
import { ResumeUploadPanel } from "@/features/resumes/resume-upload-panel";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatResumeError,
  getResumeDownload,
  listResumes,
  type Resume,
} from "@/services/resumes";

const PAGE_SIZE = 10;

export default function ResumesPage() {
  const [items, setItems] = useState<Resume[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [showUploadPanel, setShowUploadPanel] = useState(true);
  const [recentUploaded, setRecentUploaded] = useState<Resume | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [renameTarget, setRenameTarget] = useState<Resume | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Resume | null>(null);

  const fetchResumes = useCallback(async (nextOffset: number) => {
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const data = await listResumes(token, { limit: PAGE_SIZE, offset: nextOffset });
      setItems(data.items);
      setTotal(data.total);
      setOffset(data.offset);
    } catch (error) {
      setLoadError(formatResumeError(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) => listResumes(token, { limit: PAGE_SIZE, offset: 0 }, controller.signal))
      .then((data) => {
        if (controller.signal.aborted) return;
        setItems(data.items);
        setTotal(data.total);
        setOffset(data.offset);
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
  }, []);

  function handleUploaded(created: Resume) {
    setRecentUploaded(created);
    setActionError(null);
    void fetchResumes(0);
  }

  async function handleDownload(resume: Resume) {
    if (downloadingId) return;
    setActionError(null);
    setDownloadingId(resume.id);
    try {
      const token = await getClientAccessToken();
      const dl = await getResumeDownload(token, resume.id);
      window.open(dl.signed_url, "_blank", "noopener,noreferrer");
    } catch (error) {
      setActionError(formatResumeError(error));
    } finally {
      setDownloadingId(null);
    }
  }

  function handleRenamed(updated: Resume) {
    setItems((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    if (recentUploaded?.id === updated.id) {
      setRecentUploaded(updated);
    }
  }

  function handleDeleted(deletedId: string) {
    if (recentUploaded?.id === deletedId) {
      setRecentUploaded(null);
    }
    const nextOffset = items.length === 1 && offset >= PAGE_SIZE ? offset - PAGE_SIZE : offset;
    void fetchResumes(nextOffset);
  }

  const startItem = total === 0 ? 0 : offset + 1;
  const endItem = Math.min(offset + items.length, total);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Workspace"
        title="My Resumes"
        description="Upload PDF or DOCX resumes, review extracted sections, and prepare documents for role analysis."
        actions={
          <Button
            variant="primary"
            size="md"
            leftIcon={<Plus className="size-4" />}
            onClick={() => setShowUploadPanel((prev) => !prev)}
          >
            {showUploadPanel ? "Hide upload panel" : "Upload resume"}
          </Button>
        }
      />

      {showUploadPanel && <ResumeUploadPanel onUploaded={handleUploaded} />}

      {recentUploaded && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-success/25 bg-success-soft/60 px-4 py-3 text-sm text-ink"
        >
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="size-4 shrink-0 text-success" aria-hidden="true" />
            <span>
              <strong className="font-semibold">{recentUploaded.display_name}</strong> was uploaded
              and processed.
            </span>
          </div>
          <Link
            href={`/resumes/${recentUploaded.id}`}
            className="inline-flex items-center gap-1 text-xs font-semibold text-navy underline underline-offset-4 hover:no-underline"
          >
            <span>Review extracted content</span>
            <ArrowRight className="size-3.5" aria-hidden="true" />
          </Link>
        </div>
      )}

      {actionError && <ErrorState title="Resume action failed" description={actionError} />}

      <section aria-label="Resume list" className="space-y-4">
        <SectionHeading
          title="Saved resumes"
          description="Your uploaded documents are stored privately and persisted across sessions."
          action={
            <Button
              variant="ghost"
              size="sm"
              disabled={loading}
              onClick={() => void fetchResumes(offset)}
              leftIcon={<RefreshCw className={`size-3.5 ${loading ? "animate-spin" : ""}`} />}
            >
              Refresh
            </Button>
          }
        />

        {loading ? (
          <div className="space-y-3">
            <SkeletonCard />
            <SkeletonCard />
          </div>
        ) : loadError ? (
          <ErrorState
            title="Could not load resumes"
            description={loadError}
            action={
              <Button variant="outline" size="sm" onClick={() => void fetchResumes(offset)}>
                Try again
              </Button>
            }
          />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<FileText className="size-5" />}
            title="No resumes uploaded yet"
            description="Upload a text-based PDF or DOCX resume above to extract sections, preview text, and prepare for job analysis."
            action={
              !showUploadPanel ? (
                <Button
                  variant="primary"
                  size="md"
                  leftIcon={<Upload className="size-4" />}
                  onClick={() => setShowUploadPanel(true)}
                >
                  Upload resume
                </Button>
              ) : undefined
            }
          />
        ) : (
          <>
            <ResumeList
              items={items}
              total={total}
              downloadingId={downloadingId}
              onDownload={(resume) => void handleDownload(resume)}
              onRename={setRenameTarget}
              onDelete={setDeleteTarget}
            />

            {total > PAGE_SIZE && (
              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <p className="text-xs text-muted">
                  Showing {startItem}–{endItem} of {total} resumes
                </p>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset === 0 || loading}
                    onClick={() => void fetchResumes(Math.max(0, offset - PAGE_SIZE))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset + items.length >= total || loading}
                    onClick={() => void fetchResumes(offset + PAGE_SIZE)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </>
        )}
      </section>

      <RenameResumeDialog
        resume={renameTarget}
        open={Boolean(renameTarget)}
        onOpenChange={(open) => !open && setRenameTarget(null)}
        onRenamed={handleRenamed}
      />

      <DeleteResumeDialog
        resume={deleteTarget}
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
        onDeleted={handleDeleted}
      />
    </div>
  );
}
