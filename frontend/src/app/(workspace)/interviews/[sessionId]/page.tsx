"use client";

import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Flag,
  Keyboard,
  Mic,
  PauseCircle,
  Play,
  Send,
  SkipForward,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { ProgressBar } from "@/components/ui/progress-indicator";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { QuestionSpeaker } from "@/features/interviews/question-speaker";
import { VoiceRecorder } from "@/features/interviews/voice-recorder";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  completeInterviewSession,
  formatDurationSeconds,
  formatInterviewError,
  getInterviewSession,
  pauseInterviewSession,
  requestAdaptiveFollowup,
  resumeInterviewSession,
  saveAnswerDraft,
  skipInterviewQuestion,
  startInterviewSession,
  submitInterviewAnswer,
  type AnswerInputMetadata,
  type AnswerInputMode,
  type InterviewSessionDetail,
} from "@/services/interviews";
import { getSpeechCapabilities, type SpeechCapabilities } from "@/services/speech";

type SaveState = "idle" | "unsaved" | "saving" | "saved" | "failed";

export default function InterviewSessionWorkspacePage() {
  const params = useParams<{ sessionId: string }>();
  const router = useRouter();
  const sessionId = params?.sessionId ?? "";

  const [session, setSession] = useState<InterviewSessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [activeQId, setActiveQId] = useState<string | null>(null);
  const [draftText, setDraftText] = useState("");
  const [answerInputMode, setAnswerInputMode] = useState<"text" | "voice">("text");
  const [provenanceMode, setProvenanceMode] = useState<AnswerInputMode>("typed");
  const [provenanceMeta, setProvenanceMeta] = useState<AnswerInputMetadata>({});
  const [speechCaps, setSpeechCaps] = useState<SpeechCapabilities | null>(null);
  const [isSpeakingQuestion, setIsSpeakingQuestion] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [finishConfirmOpen, setFinishConfirmOpen] = useState(false);

  const autosaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!sessionId) return;
    let cancelled = false;
    void getClientAccessToken()
      .then((token) => getInterviewSession(token, sessionId))
      .then(async (data) => {
        if (cancelled) return;
        if (data.status === "completed") {
          router.replace(`/interviews/${data.id}/summary`);
          return;
        }
        if (data.status === "ready") {
          const token = await getClientAccessToken();
          data = await startInterviewSession(token, data.id);
        }
        if (cancelled) return;
        setSession(data);
        setAnswerInputMode(data.voice_preferences?.input_mode ?? "text");
        const initialId = data.current_question_id ?? data.questions[0]?.id ?? null;
        setActiveQId(initialId);
        const initialQ = data.questions.find((q) => q.id === initialId);
        setDraftText(initialQ?.answer_text ?? "");
        setProvenanceMode(initialQ?.input_mode ?? "typed");
        setProvenanceMeta(initialQ?.input_metadata ?? {});
        const token = await getClientAccessToken();
        getSpeechCapabilities(token)
          .then((caps) => {
            if (!cancelled) setSpeechCaps(caps);
          })
          .catch(() => undefined);
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoadError(formatInterviewError(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    };
  }, [sessionId, router]);

  function selectQuestion(qId: string, nextSession?: InterviewSessionDetail) {
    const src = nextSession ?? session;
    if (!src) return;
    setActiveQId(qId);
    const q = src.questions.find((item) => item.id === qId);
    setDraftText(q?.answer_text ?? "");
    setProvenanceMode(q?.input_mode ?? "typed");
    setProvenanceMeta(q?.input_metadata ?? {});
    setSaveState("idle");
  }

  function triggerDraftAutosave(
    nextValue: string,
    nextProvMode: AnswerInputMode,
    nextProvMeta: AnswerInputMetadata,
  ) {
    setSaveState("unsaved");
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    if (!session || !activeQId) return;
    const targetQ = session.questions.find((q) => q.id === activeQId);
    if (!targetQ) return;
    if (targetQ.answer_status === "submitted" && session.practice_mode === "simulated") return;

    const capturedSessionId = session.id;
    const capturedQId = activeQId;
    const capturedRev = targetQ.answer_revision;

    autosaveTimerRef.current = setTimeout(() => {
      setSaveState("saving");
      void getClientAccessToken()
        .then((token) =>
          saveAnswerDraft(token, capturedSessionId, capturedQId, {
            answer_text: nextValue,
            expected_revision: capturedRev,
            input_mode: nextProvMode,
            input_metadata: nextProvMeta,
          }),
        )
        .then((updated) => {
          setSession(updated);
          setSaveState("saved");
        })
        .catch(() => {
          setSaveState("failed");
        });
    }, 900);
  }

  function handleDraftChange(nextValue: string) {
    setDraftText(nextValue);
    let nextMode = provenanceMode;
    let nextMeta = provenanceMeta;
    if (provenanceMode === "voice_transcribed") {
      nextMode = "voice_transcribed_edited";
      nextMeta = { ...provenanceMeta, transcript_edited: true };
      setProvenanceMode(nextMode);
      setProvenanceMeta(nextMeta);
    }
    triggerDraftAutosave(nextValue, nextMode, nextMeta);
  }

  async function handleSubmitAnswer() {
    if (!session || !activeQId || !draftText.trim() || busyAction) return;
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    setBusyAction("submit");
    setActionError(null);
    const targetQ = session.questions.find((q) => q.id === activeQId);
    try {
      const token = await getClientAccessToken();
      const updated = await submitInterviewAnswer(token, session.id, activeQId, {
        answer_text: draftText.trim(),
        expected_revision: targetQ?.answer_revision,
        input_mode: provenanceMode,
        input_metadata: provenanceMeta,
      });
      setSession(updated);
      setSaveState("saved");
      if (updated.current_question_id && updated.current_question_id !== activeQId) {
        selectQuestion(updated.current_question_id, updated);
      }
    } catch (err) {
      setActionError(formatInterviewError(err));
    } finally {
      setBusyAction(null);
    }
  }

  async function handleSkipQuestion() {
    if (!session || !activeQId || busyAction) return;
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    setBusyAction("skip");
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await skipInterviewQuestion(token, session.id, activeQId);
      setSession(updated);
      setSaveState("idle");
      if (updated.current_question_id) {
        selectQuestion(updated.current_question_id, updated);
      }
    } catch (err) {
      setActionError(formatInterviewError(err));
    } finally {
      setBusyAction(null);
    }
  }

  async function handleRequestFollowup() {
    if (!session || !activeQId || busyAction) return;
    setBusyAction("followup");
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await requestAdaptiveFollowup(token, session.id, activeQId, {
        consent_external_ai: true,
      });
      setSession(updated);
      if (updated.current_question_id) {
        selectQuestion(updated.current_question_id, updated);
      }
    } catch (err) {
      setActionError(formatInterviewError(err));
    } finally {
      setBusyAction(null);
    }
  }

  async function handlePauseOrResume() {
    if (!session || busyAction) return;
    setBusyAction("pause");
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const updated =
        session.status === "paused"
          ? await resumeInterviewSession(token, session.id)
          : await pauseInterviewSession(token, session.id);
      setSession(updated);
    } catch (err) {
      setActionError(formatInterviewError(err));
    } finally {
      setBusyAction(null);
    }
  }

  async function handleComplete(confirmEarly: boolean) {
    if (!session || busyAction) return;
    setBusyAction("complete");
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      await completeInterviewSession(token, session.id, {
        confirm_early_completion: confirmEarly,
      });
      router.push(`/interviews/${session.id}/summary`);
    } catch (err) {
      const msg = formatInterviewError(err);
      if (!confirmEarly && msg.includes("still unanswered")) {
        setFinishConfirmOpen(true);
      } else {
        setActionError(msg);
      }
      setBusyAction(null);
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

  if (loadError || !session) {
    return (
      <ErrorState
        title="Unable to load interview session"
        description={loadError ?? "Interview session was not found."}
      />
    );
  }

  const activeQuestion =
    session.questions.find((q) => q.id === activeQId) ?? session.questions[0] ?? null;
  const totalQ = session.questions.length;
  const completedCount = session.answered_count + session.skipped_count;
  const progressPct = totalQ > 0 ? Math.round((completedCount / totalQ) * 100) : 0;
  const wordCount = draftText.trim() ? draftText.trim().split(/\s+/).length : 0;
  const isPaused = session.status === "paused";
  const hasFollowupChild =
    activeQuestion !== null &&
    session.questions.some((q) => q.parent_question_id === activeQuestion.id);
  const canRequestFollowup =
    activeQuestion !== null &&
    !activeQuestion.is_followup &&
    activeQuestion.answer_status === "submitted" &&
    session.adaptive_followups_enabled &&
    session.followup_count < session.max_followups &&
    !hasFollowupChild;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href="/interviews"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Mock Interviews</span>
        </Link>
        <div className="flex items-center gap-2 text-xs text-muted">
          <Clock className="size-3.5" aria-hidden="true" />
          <span>
            Active: {formatDurationSeconds(session.active_duration_seconds)} · Est.{" "}
            {session.estimated_duration_minutes}m
          </span>
        </div>
      </div>

      <PageHeader
        eyebrow={`${session.interview_type.replace(/_/g, " ")} · ${session.difficulty}`}
        title={session.target_role}
        description={`${session.company ? `${session.company} · ` : ""}${session.practice_mode.replace(/_/g, " ")} · ${completedCount} of ${totalQ} completed`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              loading={busyAction === "pause"}
              onClick={() => void handlePauseOrResume()}
              leftIcon={isPaused ? <Play className="size-3.5" /> : <PauseCircle className="size-3.5" />}
            >
              {isPaused ? "Resume" : "Pause"}
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={busyAction === "complete"}
              onClick={() => void handleComplete(false)}
              leftIcon={<Flag className="size-3.5" />}
            >
              Finish Interview
            </Button>
          </div>
        }
      />

      <ProgressBar value={progressPct} label="Session progress" />

      {actionError && <ErrorState title="Interview action failed" description={actionError} />}

      {isPaused && (
        <div className="rounded-lg border border-warning/40 bg-warning/10 p-3 text-xs text-ink">
          Interview is paused. Click <strong>Resume</strong> above when you are ready to continue.
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {session.practice_mode === "self_paced" && (
          <div className="space-y-2 lg:col-span-4">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Questions ({totalQ})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1.5 text-xs">
                {session.questions.map((q) => {
                  const selected = activeQuestion?.id === q.id;
                  return (
                    <button
                      key={q.id}
                      type="button"
                      onClick={() => selectQuestion(q.id)}
                      className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-md border px-2.5 py-2 text-left transition-colors ${
                        selected
                          ? "border-teal bg-teal/5 font-semibold text-navy"
                          : "border-line bg-surface text-ink hover:bg-canvas"
                      }`}
                    >
                      <span className="truncate">
                        Q{q.sequence_number}
                        {q.is_followup ? " (Follow-up)" : ""}: {q.topic}
                      </span>
                      <Badge
                        tone={
                          q.answer_status === "submitted"
                            ? "success"
                            : q.answer_status === "skipped"
                              ? "neutral"
                              : q.answer_status === "draft"
                                ? "warning"
                                : "neutral"
                        }
                      >
                        {q.answer_status}
                      </Badge>
                    </button>
                  );
                })}
              </CardContent>
            </Card>
          </div>
        )}

        <div className={session.practice_mode === "self_paced" ? "lg:col-span-8" : "lg:col-span-12"}>
          {activeQuestion && (
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone="navy">
                      Question {activeQuestion.sequence_number} of {totalQ}
                    </Badge>
                    <Badge tone="teal">{activeQuestion.category.replace(/_/g, " ")}</Badge>
                    <Badge tone="neutral">{activeQuestion.difficulty}</Badge>
                    {activeQuestion.is_followup && <Badge tone="warning">Adaptive Follow-up</Badge>}
                  </div>
                  <span className="text-xs text-muted">
                    {saveState === "saving"
                      ? "Saving draft..."
                      : saveState === "saved"
                        ? "Saved"
                        : saveState === "unsaved"
                          ? "Unsaved changes"
                          : saveState === "failed"
                            ? "Save failed"
                            : activeQuestion.answer_status}
                  </span>
                </div>
                <CardTitle className="pt-2 text-base leading-relaxed">
                  {activeQuestion.question_text}
                </CardTitle>
                <CardDescription>
                  Topic: {activeQuestion.topic}
                  {session.difficulty === "adaptive" && session.current_difficulty
                    ? ` · Adaptive level: ${session.current_difficulty}`
                    : ""}
                </CardDescription>
              </CardHeader>

              <CardContent className="space-y-4">
                <QuestionSpeaker
                  key={`speaker-${activeQuestion.id}`}
                  text={activeQuestion.question_text}
                  questionId={activeQuestion.id}
                  initialRate={session.voice_preferences?.speech_rate ?? 1.0}
                  autoRead={Boolean(session.voice_preferences?.read_questions_aloud) && !isPaused}
                  onSpeakingChange={setIsSpeakingQuestion}
                />

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div
                    role="group"
                    aria-label="Answer input mode"
                    className="inline-flex rounded-lg border border-line bg-canvas p-0.5 text-xs"
                  >
                    <button
                      type="button"
                      onClick={() => setAnswerInputMode("text")}
                      className={`inline-flex cursor-pointer items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors ${
                        answerInputMode === "text"
                          ? "bg-surface text-navy shadow-xs"
                          : "text-muted hover:text-navy"
                      }`}
                    >
                      <Keyboard className="size-3.5" aria-hidden="true" />
                      <span>Text</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setAnswerInputMode("voice")}
                      className={`inline-flex cursor-pointer items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors ${
                        answerInputMode === "voice"
                          ? "bg-surface text-navy shadow-xs"
                          : "text-muted hover:text-navy"
                      }`}
                    >
                      <Mic className="size-3.5" aria-hidden="true" />
                      <span>Voice</span>
                    </button>
                  </div>
                  {provenanceMode !== "typed" && (
                    <Badge tone="teal">
                      {provenanceMode === "voice_transcribed_edited"
                        ? "Voice transcript (edited)"
                        : "Voice transcript"}
                    </Badge>
                  )}
                </div>

                {answerInputMode === "voice" && (
                  <VoiceRecorder
                    key={`recorder-${activeQuestion.id}`}
                    sessionId={session.id}
                    questionId={activeQuestion.id}
                    capabilities={speechCaps}
                    existingDraftText={draftText}
                    disabled={
                      isPaused ||
                      (activeQuestion.answer_status === "submitted" &&
                        session.practice_mode === "simulated")
                    }
                    isSpeakingQuestion={isSpeakingQuestion}
                    onApplyTranscript={({ transcript, replaceExisting, metadata }) => {
                      const nextText = replaceExisting
                        ? transcript
                        : `${draftText.trim()}\n\n${transcript}`.trim();
                      const nextMode: AnswerInputMode = metadata.transcript_edited
                        ? "voice_transcribed_edited"
                        : "voice_transcribed";
                      setDraftText(nextText);
                      setProvenanceMode(nextMode);
                      setProvenanceMeta(metadata);
                      triggerDraftAutosave(nextText, nextMode, metadata);
                    }}
                  />
                )}

                <Textarea
                  rows={8}
                  placeholder="Write your response here..."
                  value={draftText}
                  onChange={(e) => handleDraftChange(e.target.value)}
                  disabled={
                    isPaused ||
                    (activeQuestion.answer_status === "submitted" &&
                      session.practice_mode === "simulated")
                  }
                />
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
                  <span>{wordCount} words</span>
                  <span>No model answers or scores are shown during the interview.</span>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="primary"
                    size="md"
                    loading={busyAction === "submit"}
                    disabled={isPaused || !draftText.trim() || busyAction !== null}
                    onClick={() => void handleSubmitAnswer()}
                    leftIcon={<Send className="size-4" />}
                  >
                    Submit Answer
                  </Button>
                  <Button
                    variant="outline"
                    size="md"
                    loading={busyAction === "skip"}
                    disabled={isPaused || busyAction !== null}
                    onClick={() => void handleSkipQuestion()}
                    leftIcon={<SkipForward className="size-4" />}
                  >
                    Skip Question
                  </Button>
                  {canRequestFollowup && (
                    <Button
                      variant="outline"
                      size="md"
                      loading={busyAction === "followup"}
                      disabled={isPaused || busyAction !== null}
                      onClick={() => void handleRequestFollowup()}
                      leftIcon={<Sparkles className="size-4 text-teal" />}
                    >
                      Ask Adaptive Follow-up ({session.followup_count}/{session.max_followups})
                    </Button>
                  )}
                </div>

                {activeQuestion.answer_status === "submitted" && (
                  <p className="flex items-center gap-1.5 text-xs text-success">
                    <CheckCircle2 className="size-4" aria-hidden="true" />
                    <span>Answer submitted.</span>
                  </p>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      <Dialog
        open={finishConfirmOpen}
        onOpenChange={(o) => busyAction !== "complete" && setFinishConfirmOpen(o)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Finish interview early?</DialogTitle>
            <DialogDescription>
              Some questions are still unanswered or in draft. Finishing now will mark remaining
              unanswered questions as skipped and preserve all submitted answers.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              size="md"
              disabled={busyAction === "complete"}
              onClick={() => setFinishConfirmOpen(false)}
            >
              Continue Interview
            </Button>
            <Button
              variant="primary"
              size="md"
              loading={busyAction === "complete"}
              onClick={() => void handleComplete(true)}
            >
              Complete Interview
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
