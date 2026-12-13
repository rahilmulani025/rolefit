"use client";

import {
  ArrowRight,
  CheckCircle2,
  Clock,
  MessageSquareText,
  PauseCircle,
  Play,
  Plus,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge, type BadgeTone } from "@/components/ui/badge";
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
  deleteInterviewSession,
  formatDurationSeconds,
  formatInterviewError,
  listInterviewSessions,
  type InterviewSessionSummary,
  type SessionStatus,
} from "@/services/interviews";

function statusTone(status: SessionStatus): BadgeTone {
  if (status === "completed") return "success";
  if (status === "in_progress" || status === "ready") return "teal";
  if (status === "paused") return "warning";
  return "neutral";
}

export default function InterviewsHubPage() {
  const [sessions, setSessions] = useState<InterviewSessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "active" | "completed">("all");
  const [deleteTarget, setDeleteTarget] = useState<InterviewSessionSummary | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void getClientAccessToken()
      .then((token) => listInterviewSessions(token, { limit: 30, offset: 0 }))
      .then((res) => {
        if (!cancelled) setSessions(res.items);
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(formatInterviewError(error));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleDelete() {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      const token = await getClientAccessToken();
      await deleteInterviewSession(token, deleteTarget.id);
      setSessions((prev) => prev.filter((s) => s.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (error) {
      setLoadError(formatInterviewError(error));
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

  const activeSessions = sessions.filter(
    (s) => s.status === "ready" || s.status === "in_progress" || s.status === "paused",
  );
  const completedSessions = sessions.filter((s) => s.status === "completed");
  const filtered = sessions.filter((s) => {
    if (filter === "active")
      return s.status === "ready" || s.status === "in_progress" || s.status === "paused";
    if (filter === "completed") return s.status === "completed";
    return true;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Preparation"
        title="Mock Interviews"
        description="Practice personalized technical, behavioral, and project-based interviews grounded in your job analysis, resume profile, or target role."
        actions={
          <Link
            href="/interviews/new"
            className={buttonClassName({ variant: "primary", size: "sm" })}
          >
            <Plus className="size-4" aria-hidden="true" />
            <span>Start New Interview</span>
          </Link>
        }
      />

      {loadError && <ErrorState title="Unable to load mock interviews" description={loadError} />}

      {activeSessions.length > 0 && (
        <Card className="border-l-4 border-l-teal">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <PauseCircle className="size-4 text-teal" aria-hidden="true" />
              <span>Continue Unfinished Interview</span>
            </CardTitle>
            <CardDescription>
              {activeSessions[0].target_role}
              {activeSessions[0].company ? ` · ${activeSessions[0].company}` : ""} ·{" "}
              {activeSessions[0].answered_count}/{activeSessions[0].primary_question_count} answered
            </CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            <Link
              href={`/interviews/${activeSessions[0].id}`}
              className={buttonClassName({ variant: "primary", size: "sm" })}
            >
              <Play className="size-3.5" aria-hidden="true" />
              <span>Continue Interview</span>
            </Link>
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <span>{sessions.length} total</span>
          <span>·</span>
          <span>{activeSessions.length} active/paused</span>
          <span>·</span>
          <span>{completedSessions.length} completed</span>
        </div>
        <div className="flex items-center gap-1.5">
          {(
            [
              ["all", "All"],
              ["active", "Active & Paused"],
              ["completed", "Completed"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                filter === key
                  ? "bg-navy text-white"
                  : "bg-surface-subtle text-muted hover:text-navy"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          icon={<MessageSquareText className="size-6" />}
          title="No mock interviews yet"
          description="Create a personalized interview from a completed job analysis, a confirmed resume profile, or any target role."
          action={
            <Link
              href="/interviews/new"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              Start New Interview
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((sess) => {
            const isCompleted = sess.status === "completed";
            return (
              <Card key={sess.id}>
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{sess.target_role}</CardTitle>
                      <CardDescription>
                        {sess.company ? `${sess.company} · ` : ""}
                        {sess.interview_type.replace(/_/g, " ")} · {sess.difficulty} ·{" "}
                        {sess.practice_mode.replace(/_/g, " ")}
                      </CardDescription>
                    </div>
                    <Badge tone={statusTone(sess.status)}>{sess.status.replace(/_/g, " ")}</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="flex flex-wrap items-center gap-3 text-muted">
                    <span>
                      {sess.answered_count}/{sess.primary_question_count} primary answered
                      {sess.followup_count > 0 ? ` (+${sess.followup_count} follow-up)` : ""}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="size-3.5" aria-hidden="true" />
                      {sess.active_duration_seconds > 0
                        ? formatDurationSeconds(sess.active_duration_seconds)
                        : `Est. ${sess.estimated_duration_minutes}m`}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={
                        isCompleted
                          ? `/interviews/${sess.id}/summary`
                          : `/interviews/${sess.id}`
                      }
                      className={buttonClassName({
                        variant: isCompleted ? "outline" : "primary",
                        size: "sm",
                      })}
                    >
                      {isCompleted ? (
                        <>
                          <CheckCircle2 className="size-3.5" aria-hidden="true" />
                          <span>View Summary</span>
                        </>
                      ) : (
                        <>
                          <span>Continue</span>
                          <ArrowRight className="size-3.5" aria-hidden="true" />
                        </>
                      )}
                    </Link>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setDeleteTarget(sess)}
                      leftIcon={<Trash2 className="size-3.5 text-danger" />}
                    >
                      Delete
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Dialog open={!!deleteTarget} onOpenChange={(o) => !deleting && !o && setDeleteTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete mock interview session?</DialogTitle>
            <DialogDescription>
              This permanently removes the session for{" "}
              <span className="font-semibold text-ink">{deleteTarget?.target_role}</span> and its
              saved answers.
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
              onClick={() => void handleDelete()}
            >
              Delete session
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
