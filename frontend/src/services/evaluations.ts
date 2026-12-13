import { ApiError, apiRequest } from "@/lib/api-client";

export type CriterionScoreItem = {
  criterion_id: string;
  label: string;
  rating: number;
  original_weight: number;
  effective_weight: number;
  applicable: boolean;
  explanation: string;
  evidence_references: string[];
};

export type ConceptAssessmentItem = {
  concept: string;
  status: "demonstrated" | "missing" | "incorrect" | "alternative_valid";
  explanation: string;
  evidence_excerpt: string | null;
};

export type AnswerEvaluationItem = {
  id: string;
  evaluation_run_id: string;
  session_id: string;
  question_id: string;
  sequence_number: number;
  question_text: string;
  category: string;
  difficulty: string;
  is_followup: boolean;
  answer_status: string;
  submitted_answer: string;
  rubric_id: string;
  rubric_version: string;
  criterion_assessments: CriterionScoreItem[];
  concept_assessments: ConceptAssessmentItem[];
  evidence_references: string[];
  strengths: string[];
  improvement_areas: string[];
  feedback: string;
  suggested_answer: string;
  study_topics: string[];
  assessment_limitations: string[];
  weighted_score: number | null;
  status: string;
  error_message: string | null;
};

export type CategoryScoreSummary = {
  category: string;
  total_primary: number;
  submitted: number;
  evaluated: number;
  skipped: number;
  mean_score: number | null;
  answer_coverage_pct: number;
  evaluation_coverage_pct: number;
};

export type PreparationPlanItem = {
  topic: string;
  priority: "high" | "medium" | "low";
  reason: string;
  related_question_ids: string[];
  concepts_to_revise: string[];
  suggested_activity: string;
  estimated_study_minutes: number | null;
};

export type PerformanceReport = {
  id: string;
  session_id: string;
  evaluation_run_id: string;
  target_role: string;
  company: string | null;
  context_type: string;
  interview_type: string;
  difficulty: string;
  report_version: number;
  scoring_methodology_version: string;
  primary_answer_quality: number | null;
  primary_answer_coverage: number;
  primary_coverage_adjusted_score: number | null;
  followup_answer_quality: number | null;
  category_scores: CategoryScoreSummary[];
  completion_statistics: {
    total_questions?: number;
    primary_questions?: number;
    followup_questions?: number;
    answered_questions?: number;
    skipped_questions?: number;
    overall_answer_coverage_pct?: number;
  };
  evaluation_coverage: {
    total_eligible?: number;
    evaluated_count?: number;
    failed_count?: number;
    coverage_pct?: number;
  };
  strengths: string[];
  improvement_areas: string[];
  preparation_plan: PreparationPlanItem[];
  assessment_limitations: string[];
  answers: AnswerEvaluationItem[];
  created_at: string;
};

export type EvaluationRun = {
  id: string;
  session_id: string;
  evaluation_version: number;
  rubric_version: string;
  scoring_methodology_version: string;
  prompt_version: string;
  provider: string;
  model: string;
  status: string;
  total_eligible_answers: number;
  evaluated_answer_count: number;
  failed_answer_count: number;
  revision: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  report: PerformanceReport | null;
};

export type PerformanceReportSummary = {
  id: string;
  session_id: string;
  evaluation_run_id: string;
  target_role: string;
  company: string | null;
  interview_type: string;
  difficulty: string;
  report_version: number;
  primary_answer_quality: number | null;
  primary_answer_coverage: number;
  primary_coverage_adjusted_score: number | null;
  followup_answer_quality: number | null;
  evaluation_status: string;
  created_at: string;
};

export type PerformanceOverview = {
  evaluated_interviews_count: number;
  completed_interviews_count: number;
  successfully_evaluated_count: number;
  partially_evaluated_count: number;
  failed_evaluations_count: number;
  awaiting_evaluation_count: number;
  average_primary_answer_quality: number | null;
  average_primary_answer_coverage: number | null;
  latest_report: PerformanceReportSummary | null;
  category_averages: Array<{ category: string; mean_score: number; sample_count: number }>;
  top_study_topics: Array<{ topic: string; occurrences: number }>;
  chronological_points: PerformanceReportSummary[];
};

export async function requestInterviewEvaluation(
  accessToken: string,
  sessionId: string,
  payload: { consent_external_ai: boolean; force_reevaluation?: boolean },
): Promise<EvaluationRun> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/evaluations`,
    (v) => v as EvaluationRun,
    { method: "POST", accessToken, json: payload, timeoutMs: 120_000 },
  );
}

export async function getLatestSessionEvaluation(
  accessToken: string,
  sessionId: string,
): Promise<EvaluationRun | null> {
  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/evaluations`,
    (v) => (v as EvaluationRun | null) ?? null,
    { accessToken },
  );
}

export async function retryInterviewEvaluation(
  accessToken: string,
  evaluationId: string,
  payload: { consent_external_ai: boolean } = { consent_external_ai: true },
): Promise<EvaluationRun> {
  return apiRequest(
    `/api/v1/interview-evaluations/${encodeURIComponent(evaluationId)}/retry`,
    (v) => v as EvaluationRun,
    { method: "POST", accessToken, json: payload, timeoutMs: 120_000 },
  );
}

export async function listPerformanceReports(
  accessToken: string,
  params: {
    limit?: number;
    offset?: number;
    role?: string;
    interview_type?: string;
    difficulty?: string;
  } = {},
): Promise<{ items: PerformanceReportSummary[]; total: number; limit: number; offset: number }> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set("limit", String(params.limit));
  if (params.offset !== undefined) qs.set("offset", String(params.offset));
  if (params.role) qs.set("role", params.role);
  if (params.interview_type) qs.set("interview_type", params.interview_type);
  if (params.difficulty) qs.set("difficulty", params.difficulty);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest(
    `/api/v1/performance/reports${suffix}`,
    (v) => v as { items: PerformanceReportSummary[]; total: number; limit: number; offset: number },
    { accessToken },
  );
}

export async function getPerformanceOverview(
  accessToken: string,
): Promise<PerformanceOverview> {
  return apiRequest(
    "/api/v1/performance/overview",
    (v) => v as PerformanceOverview,
    { accessToken },
  );
}

export function formatScoreOrUnavailable(score: number | null | undefined): string {
  if (score === null || score === undefined) return "Unavailable";
  return `${score.toFixed(1)}%`;
}

export function formatEvaluationError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.detail ?? error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unexpected evaluation error occurred.";
}
