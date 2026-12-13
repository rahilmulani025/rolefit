import { ApiError, apiRequest } from "@/lib/api-client";

export type ContextType = "job_analysis" | "resume_profile" | "role_only";
export type InterviewType =
  | "technical"
  | "behavioral"
  | "project_based"
  | "role_specific"
  | "resume_based"
  | "mixed";
export type DifficultyLevel = "beginner" | "intermediate" | "advanced" | "adaptive";
export type PracticeMode = "self_paced" | "simulated";
export type SessionStatus =
  | "generating"
  | "ready"
  | "in_progress"
  | "paused"
  | "completed"
  | "abandoned"
  | "generation_failed";
export type AnswerStatus = "unanswered" | "draft" | "submitted" | "skipped";
export type AnswerInputMode = "typed" | "voice_transcribed" | "voice_transcribed_edited";

export type AnswerInputMetadata = {
  transcription_provider?: string | null;
  transcription_model?: string | null;
  audio_duration_seconds?: number | null;
  transcript_edited?: boolean;
};

export type VoicePreferences = {
  input_mode: "text" | "voice";
  read_questions_aloud: boolean;
  speech_language: string;
  speech_rate: number;
  require_transcript_review: boolean;
};

export type AdaptiveDecisionSummary = {
  id: string;
  triggering_answer_id: string;
  policy_version: string;
  recent_average_score: number | null;
  previous_difficulty: string;
  new_difficulty: string;
  reason_code: string;
  affected_question_id: string | null;
  application_status: string;
  created_at: string;
};

export type PublicInterviewQuestion = {
  id: string;
  session_id: string;
  sequence_number: number;
  question_text: string;
  category: string;
  difficulty: string;
  topic: string;
  parent_question_id: string | null;
  is_followup: boolean;
  estimated_answer_duration_seconds: number;
  answer_text: string;
  answer_status: AnswerStatus;
  input_mode: AnswerInputMode;
  input_metadata: AnswerInputMetadata;
  answer_revision: number;
  submitted_at: string | null;
  created_at: string;
};

export type InterviewSessionSummary = {
  id: string;
  context_type: ContextType;
  target_role: string;
  company: string | null;
  interview_type: InterviewType;
  difficulty: DifficultyLevel;
  practice_mode: PracticeMode;
  status: SessionStatus;
  primary_question_count: number;
  followup_count: number;
  answered_count: number;
  skipped_count: number;
  estimated_duration_minutes: number;
  active_duration_seconds: number;
  revision: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
};

export type InterviewSessionDetail = InterviewSessionSummary & {
  candidate_profile_id: string | null;
  analysis_id: string | null;
  resume_version_id: string | null;
  focus_topic?: string | null;
  current_difficulty?: string;
  adaptive_followups_enabled: boolean;
  max_followups: number;
  voice_preferences?: VoicePreferences;
  current_question_id: string | null;
  warnings: string[];
  adaptive_decisions?: AdaptiveDecisionSummary[];
  questions: PublicInterviewQuestion[];
};

export type InterviewSessionListResponse = {
  items: InterviewSessionSummary[];
  total: number;
  limit: number;
  offset: number;
};

export type InterviewCompletionSummary = {
  session_id: string;
  target_role: string;
  company: string | null;
  context_type: ContextType;
  interview_type: InterviewType;
  difficulty: DifficultyLevel;
  practice_mode: PracticeMode;
  status: SessionStatus;
  total_questions: number;
  primary_questions: number;
  followup_questions: number;
  answered_questions: number;
  skipped_questions: number;
  unanswered_questions: number;
  active_duration_seconds: number;
  estimated_duration_minutes: number;
  categories_covered: string[];
  completed_at: string | null;
  evaluation_status: "pending_m9_evaluation";
  questions_and_answers: PublicInterviewQuestion[];
};

export type CreateInterviewPayload = {
  context_type: ContextType;
  candidate_profile_id?: string | null;
  analysis_id?: string | null;
  resume_version_id?: string | null;
  target_role?: string | null;
  company?: string | null;
  job_description?: string | null;
  focus_topic?: string | null;
  interview_type: InterviewType;
  difficulty: DifficultyLevel;
  primary_question_count: 5 | 10 | 15 | 20;
  practice_mode: PracticeMode;
  adaptive_followups_enabled: boolean;
  max_followups?: number;
  adaptive_difficulty_consent?: boolean;
  voice_preferences?: VoicePreferences;
  external_processing_consent: boolean;
};

export async function createInterviewSession(
  accessToken: string,
  payload: CreateInterviewPayload,
): Promise<InterviewSessionDetail> {
  return apiRequest(
    "/api/v1/interview-sessions",
    (v) => v as InterviewSessionDetail,
    {
      method: "POST",
      accessToken,
      json: payload,
      timeoutMs: 120_000,
    },
  );
}

export async function listInterviewSessions(
  accessToken: string,
  params: { limit?: number; offset?: number; status?: string } = {},
): Promise<InterviewSessionListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set("limit", String(params.limit));
  if (params.offset !== undefined) qs.set("offset", String(params.offset));
  if (params.status) qs.set("status", params.status);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest(
    `/api/v1/interview-sessions${suffix}`,
    (v) => v as InterviewSessionListResponse,
    { accessToken },
  );
}

export async function getInterviewSession(
  accessToken: string,
  sessionId: string,
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}`,
    (v) => v as InterviewSessionDetail,
    { accessToken },
  );
}

export async function startInterviewSession(
  accessToken: string,
  sessionId: string,
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/start`,
    (v) => v as InterviewSessionDetail,
    { method: "POST", accessToken },
  );
}

export async function pauseInterviewSession(
  accessToken: string,
  sessionId: string,
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/pause`,
    (v) => v as InterviewSessionDetail,
    { method: "POST", accessToken },
  );
}

export async function resumeInterviewSession(
  accessToken: string,
  sessionId: string,
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/resume`,
    (v) => v as InterviewSessionDetail,
    { method: "POST", accessToken },
  );
}

export async function saveAnswerDraft(
  accessToken: string,
  sessionId: string,
  questionId: string,
  payload: {
    answer_text: string;
    expected_revision?: number;
    input_mode?: AnswerInputMode;
    input_metadata?: AnswerInputMetadata;
  },
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}/answer`,
    (v) => v as InterviewSessionDetail,
    { method: "PUT", accessToken, json: payload },
  );
}

export async function submitInterviewAnswer(
  accessToken: string,
  sessionId: string,
  questionId: string,
  payload: {
    answer_text: string;
    expected_revision?: number;
    input_mode?: AnswerInputMode;
    input_metadata?: AnswerInputMetadata;
  },
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}/submit`,
    (v) => v as InterviewSessionDetail,
    { method: "POST", accessToken, json: payload, timeoutMs: 120_000 },
  );
}

export async function skipInterviewQuestion(
  accessToken: string,
  sessionId: string,
  questionId: string,
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}/skip`,
    (v) => v as InterviewSessionDetail,
    { method: "POST", accessToken },
  );
}

export async function requestAdaptiveFollowup(
  accessToken: string,
  sessionId: string,
  questionId: string,
  payload: { consent_external_ai: boolean } = { consent_external_ai: true },
): Promise<InterviewSessionDetail> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}/followup`,
    (v) => v as InterviewSessionDetail,
    { method: "POST", accessToken, json: payload, timeoutMs: 60_000 },
  );
}

export async function completeInterviewSession(
  accessToken: string,
  sessionId: string,
  payload: { confirm_early_completion: boolean },
): Promise<InterviewCompletionSummary> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/complete`,
    (v) => v as InterviewCompletionSummary,
    { method: "POST", accessToken, json: payload },
  );
}

export async function getInterviewSummary(
  accessToken: string,
  sessionId: string,
): Promise<InterviewCompletionSummary> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/summary`,
    (v) => v as InterviewCompletionSummary,
    { accessToken },
  );
}

export async function deleteInterviewSession(
  accessToken: string,
  sessionId: string,
): Promise<void> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}`,
    () => undefined,
    { method: "DELETE", accessToken },
  );
}

export function formatDurationSeconds(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  if (mins === 0) return `${secs}s`;
  return `${mins}m ${secs}s`;
}

export function formatInterviewError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.detail ?? error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unexpected mock interview error occurred.";
}
