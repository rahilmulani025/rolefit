import { ApiError, apiRequest } from "@/lib/api-client";

export type AnalysisStatus = "completed" | "completed_with_warnings" | "failed";
export type RequirementPriority = "required" | "preferred" | "contextual";
export type RequirementCategory =
  | "technical_skill"
  | "soft_skill"
  | "experience"
  | "education"
  | "certification"
  | "responsibility"
  | "domain_knowledge"
  | "other";

export type MatchClassification =
  | "matched"
  | "partial_match"
  | "not_evidenced"
  | "underrepresented"
  | "not_assessable";

export type MatchingMethod = "exact" | "alias" | "fuzzy" | "semantic_ai" | "rule_based";

export type JobEvidenceReference = {
  source_excerpt: string;
  line_hint: number | null;
};

export type ExtractedRequirement = {
  id: string;
  description: string;
  category: RequirementCategory;
  priority: RequirementPriority;
  alternatives: string[];
  min_years: number | null;
  evidence: JobEvidenceReference[];
};

export type JobRequirementsData = {
  schema_version: string;
  job_title: string | null;
  company_name: string | null;
  seniority: string | null;
  employment_type: string | null;
  required_technical_skills: ExtractedRequirement[];
  preferred_technical_skills: ExtractedRequirement[];
  required_soft_skills: ExtractedRequirement[];
  preferred_soft_skills: ExtractedRequirement[];
  minimum_experience_years: number | null;
  experience_requirements: ExtractedRequirement[];
  education_requirements: ExtractedRequirement[];
  certifications: ExtractedRequirement[];
  responsibilities: ExtractedRequirement[];
  domain_knowledge: ExtractedRequirement[];
  relevant_keywords: string[];
  other_requirements: ExtractedRequirement[];
  warnings: string[];
};

export type CandidateMatchEvidence = {
  source_type: string;
  label: string;
  excerpt: string | null;
};

export type RequirementMatchResult = {
  requirement_id: string;
  description: string;
  category: RequirementCategory;
  priority: RequirementPriority;
  classification: MatchClassification;
  matching_method: MatchingMethod;
  explanation: string;
  candidate_evidence: CandidateMatchEvidence[];
  job_evidence: JobEvidenceReference[];
  review_warning: string | null;
};

export type ImprovementOpportunity = {
  category: string;
  priority: string;
  title: string;
  rationale: string;
  requirement_id: string | null;
};

export type AnalysisResponse = {
  id: string;
  resume_id: string;
  resume_display_name: string;
  candidate_profile_id: string;
  target_job: {
    id: string;
    role_title: string;
    company_name: string | null;
    location: string | null;
  };
  analysis_status: AnalysisStatus;
  matching_version: string;
  scoring_version: string;
  overall_score: number | null;
  interpretation: string;
  component_scores: Record<string, number | null>;
  default_weights: Record<string, number>;
  effective_weights: Record<string, number>;
  assessment_coverage: {
    assessed_components?: string[];
    not_assessable_components?: string[];
    total_requirements?: number;
    component_details?: Record<string, Record<string, unknown>>;
  };
  requirements: JobRequirementsData;
  match_results: RequirementMatchResult[];
  gap_analysis: Record<string, RequirementMatchResult[]>;
  improvement_opportunities: ImprovementOpportunity[];
  warnings: string[];
  created_at: string;
  updated_at: string;
};

export type AnalysisSummaryItem = {
  id: string;
  resume_id: string;
  resume_display_name: string;
  role_title: string;
  company_name: string | null;
  analysis_status: AnalysisStatus;
  overall_score: number | null;
  interpretation: string;
  created_at: string;
};

export type AnalysisListResponse = {
  items: AnalysisSummaryItem[];
  total: number;
  limit: number;
  offset: number;
};

export type AnalysisDeleteResponse = {
  id: string;
  deleted: boolean;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function asString(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function asNullableString(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function asNullableNumber(value: unknown): number | null {
  return typeof value === "number" && !Number.isNaN(value) ? value : null;
}

export function decodeAnalysis(value: unknown): AnalysisResponse {
  if (!isRecord(value) || !isRecord(value.target_job)) {
    throw new Error("Unexpected analysis response");
  }
  return value as unknown as AnalysisResponse;
}

export function decodeAnalysisList(value: unknown): AnalysisListResponse {
  if (!isRecord(value) || !Array.isArray(value.items)) {
    throw new Error("Unexpected analysis list response");
  }
  return {
    items: value.items.filter(isRecord).map((item) => ({
      id: asString(item.id),
      resume_id: asString(item.resume_id),
      resume_display_name: asString(item.resume_display_name),
      role_title: asString(item.role_title),
      company_name: asNullableString(item.company_name),
      analysis_status: (asString(item.analysis_status, "completed") as AnalysisStatus),
      overall_score: asNullableNumber(item.overall_score),
      interpretation: asString(item.interpretation),
      created_at: asString(item.created_at),
    })),
    total: typeof value.total === "number" ? value.total : 0,
    limit: typeof value.limit === "number" ? value.limit : 20,
    offset: typeof value.offset === "number" ? value.offset : 0,
  };
}

function requireToken(accessToken: string): void {
  if (!accessToken) throw new ApiError(401, "unauthorized", "Sign in to continue.");
}

export function createAnalysis(
  accessToken: string,
  payload: {
    resume_id: string;
    role_title: string;
    company_name?: string;
    location?: string;
    job_description: string;
    consent_external_ai: boolean;
    allow_fallback?: boolean;
  },
  signal?: AbortSignal,
): Promise<AnalysisResponse> {
  requireToken(accessToken);
  return apiRequest("analyses", decodeAnalysis, {
    method: "POST",
    accessToken,
    json: payload,
    timeoutMs: 120_000,
    signal,
  });
}

export function listAnalyses(
  accessToken: string,
  params: { limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<AnalysisListResponse> {
  requireToken(accessToken);
  const query = new URLSearchParams();
  if (typeof params.limit === "number") query.set("limit", String(params.limit));
  if (typeof params.offset === "number") query.set("offset", String(params.offset));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest(`analyses${suffix}`, decodeAnalysisList, { accessToken, signal });
}

export function getAnalysis(
  accessToken: string,
  analysisId: string,
  signal?: AbortSignal,
): Promise<AnalysisResponse> {
  requireToken(accessToken);
  return apiRequest(`analyses/${encodeURIComponent(analysisId)}`, decodeAnalysis, {
    accessToken,
    signal,
  });
}

export function deleteAnalysis(
  accessToken: string,
  analysisId: string,
  signal?: AbortSignal,
): Promise<AnalysisDeleteResponse> {
  requireToken(accessToken);
  return apiRequest(
    `analyses/${encodeURIComponent(analysisId)}`,
    (val) => {
      if (!isRecord(val)) throw new Error("Unexpected delete response");
      return { id: asString(val.id), deleted: Boolean(val.deleted) };
    },
    { method: "DELETE", accessToken, signal },
  );
}

export function reanalyzeJob(
  accessToken: string,
  analysisId: string,
  options: { consentExternalAi: boolean; allowFallback?: boolean },
  signal?: AbortSignal,
): Promise<AnalysisResponse> {
  requireToken(accessToken);
  return apiRequest(
    `analyses/${encodeURIComponent(analysisId)}/reanalyze`,
    decodeAnalysis,
    {
      method: "POST",
      accessToken,
      json: {
        consent_external_ai: options.consentExternalAi,
        allow_fallback: Boolean(options.allowFallback),
      },
      timeoutMs: 120_000,
      signal,
    },
  );
}

export function formatInterpretationLabel(code: string): string {
  switch (code) {
    case "strong_alignment":
      return "Strong alignment (85–100)";
    case "good_alignment":
      return "Good alignment (70–84.99)";
    case "moderate_alignment":
      return "Moderate alignment (50–69.99)";
    case "limited_alignment":
      return "Limited alignment (below 50)";
    default:
      return "Insufficient evidence";
  }
}

const ANALYSIS_ERRORS: Record<string, string> = {
  ai_consent_required: "Please confirm external AI processing before running the analysis.",
  candidate_profile_required:
    "Generate and confirm a candidate profile for this resume before running job analysis.",
  candidate_profile_not_confirmed:
    "Please review and confirm your candidate profile before running job analysis.",
  unusable_resume_extraction: "No usable text was extracted from this resume.",
  analysis_in_progress: "An analysis is already running for this resume and job description.",
  analysis_not_found: "This job analysis could not be found.",
  ai_not_configured: "AI analysis is not configured on the server.",
  ai_rate_limited: "AI provider rate limit reached. Please try again in a moment.",
  ai_timeout: "Job analysis timed out. Please try again.",
  unauthorized: "Your session has expired. Please sign in again.",
};

export function formatAnalysisError(error: unknown): string {
  if (error instanceof DOMException && error.name === "AbortError") {
    return "The analysis request was cancelled.";
  }
  if (error instanceof ApiError) {
    if (error.code && error.code in ANALYSIS_ERRORS) {
      return ANALYSIS_ERRORS[error.code];
    }
    if (error.status === 401) return ANALYSIS_ERRORS.unauthorized;
    if (error.detail) return error.detail;
    return "Could not complete the job analysis request.";
  }
  if (error instanceof Error && error.name === "TimeoutError") {
    return "The job analysis timed out. Please try again.";
  }
  return "Unable to reach the RoleFit API. Check your connection and try again.";
}
