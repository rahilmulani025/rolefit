"use client";

import { ArrowRight, Briefcase, Plus, RefreshCw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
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
  deleteAnalysis,
  formatAnalysisError,
  formatInterpretationLabel,
  listAnalyses,
  type AnalysisSummaryItem,
} from "@/services/analyses";

const PAGE_SIZE = 10;

export default function AnalysisHistoryPage() {
  const [items, setItems] = useState<AnalysisSummaryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<AnalysisSummaryItem | null>(null);
  const [deleting, setDeleting] = useState(false);

  const fetchHistory = useCallback(async (nextOffset: number) => {
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const data = await listAnalyses(token, { limit: PAGE_SIZE, offset: nextOffset });
      setItems(data.items);
      setTotal(data.total);
      setOffset(data.offset);
    } catch (error) {
      setLoadError(formatAnalysisError(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) => listAnalyses(token, { limit: PAGE_SIZE, offset: 0 }, controller.signal))
      .then((data) => {
        if (controller.signal.aborted) return;
        setItems(data.items);
        setTotal(data.total);
        setOffset(data.offset);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setLoadError(formatAnalysisError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  async function handleConfirmDelete() {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      const token = await getClientAccessToken();
      await deleteAnalysis(token, deleteTarget.id);
      setDeleteTarget(null);
      const nextOffset = items.length === 1 && offset >= PAGE_SIZE ? offset - PAGE_SIZE : offset;
      void fetchHistory(nextOffset);
    } catch (error) {
      setLoadError(formatAnalysisError(error));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Job Analysis"
        title="Analysis history"
        description="Review past RoleFit job comparisons, scores, and evidence-grounded gaps."
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              disabled={loading}
              onClick={() => void fetchHistory(offset)}
              leftIcon={<RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} />}
            >
              Refresh
            </Button>
            <Link
              href="/analysis/new"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              <Plus className="size-4" aria-hidden="true" />
              <span>New analysis</span>
            </Link>
          </div>
        }
      />

      {loading ? (
        <div className="space-y-3">
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : loadError ? (
        <ErrorState
          title="Could not load analysis history"
          description={loadError}
          action={
            <Button variant="outline" size="sm" onClick={() => void fetchHistory(offset)}>
              Try again
            </Button>
          }
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="size-5" />}
          title="No job analyses yet"
          description="Select a confirmed candidate profile and compare it against a target job description."
          action={
            <Link
              href="/analysis/new"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              Analyze a new job
            </Link>
          }
        />
      ) : (
        <>
          <div className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center sm:px-5"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/analysis/${item.id}`}
                      className="truncate text-sm font-semibold text-navy hover:underline"
                    >
                      {item.role_title}
                    </Link>
                    {item.overall_score !== null && (
                      <Badge tone={item.overall_score >= 70 ? "success" : "teal"}>
                        Score: {item.overall_score.toFixed(1)}
                      </Badge>
                    )}
                    <Badge tone="neutral">{formatInterpretationLabel(item.interpretation)}</Badge>
                  </div>
                  <p className="mt-1 truncate text-xs text-muted">
                    {item.company_name ? `${item.company_name} · ` : ""}
                    Resume: {item.resume_display_name} ·{" "}
                    {new Date(item.created_at).toLocaleDateString("en-US", {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-2 self-end sm:self-center">
                  <Link
                    href={`/analysis/${item.id}`}
                    className={buttonClassName({ variant: "outline", size: "sm" })}
                  >
                    <span>View results</span>
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </Link>
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Delete analysis for ${item.role_title}`}
                    onClick={() => setDeleteTarget(item)}
                  >
                    <Trash2 className="size-4 text-danger" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            ))}
          </div>

          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between pt-1">
              <p className="text-xs text-muted">
                Showing {offset + 1}–{Math.min(offset + items.length, total)} of {total}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={offset === 0 || loading}
                  onClick={() => void fetchHistory(Math.max(0, offset - PAGE_SIZE))}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={offset + items.length >= total || loading}
                  onClick={() => void fetchHistory(offset + PAGE_SIZE)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </>
      )}

      <Dialog open={Boolean(deleteTarget)} onOpenChange={(o) => !deleting && !o && setDeleteTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete analysis?</DialogTitle>
            <DialogDescription>
              Permanently delete the analysis for{" "}
              <span className="font-semibold text-ink">{deleteTarget?.role_title}</span>?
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
              onClick={() => void handleConfirmDelete()}
            >
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
