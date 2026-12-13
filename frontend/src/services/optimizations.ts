import { ApiError, apiRequest } from "@/lib/api-client";

export type DocumentProvenance =
  | "original_resume"
  | "ai_extracted"
  | "user_added"
  | "user_corrected"
  | "optimization_accepted"
  | "optimization_edited";

export type RecommendationCategory =
  | "professional_summary"
  | "skills_organization"
  | "experience_rewrite"
  | "internship_rewrite"
  | "project_rewrite"
  | "keyword_alignment"
  | "section_reordering"
  | "clarity_improvement"
  | "grammar_improvement"
  | "achievement_emphasis"
  | "education_presentation"
  | "certification_presentation"
  | "clarification_required"
  | "skill_development";

export type OperationType =
  | "replace_text"
  | "add_supported_entry"
  | "remove_redundant_content"
  | "reorder_section"
  | "reorder_entries"
  | "reorganize_skills"
  | "request_clarification"
  | "advisory_only";

export type RecommendationPriority = "high" | "medium" | "low";
export type ValidationStatus = "valid" | "needs_clarification" | "rejected_unsupported";
export type ReviewStatus = "pending" | "accepted" | "rejected" | "edited";

export type EvidenceReference = {
  source_section_id: string | null;
  source_page: number | null;
  source_paragraph: number | null;
  source_excerpt: string;
};

export type ContactInformationBlock = {
  full_name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  links: string[];
  raw_lines: string[];
};

export type DocumentSkillItem = {
  id: string;
  name: string;
  category: string | null;
  origin: DocumentProvenance;
  evidence_references: EvidenceReference[];
};

export type DocumentTextItem = {
  id: string;
  text: string;
  origin: DocumentProvenance;
  evidence_references: EvidenceReference[];
};

export type DocumentEducationEntry = {
  id: string;
  institution: string;
  degree: string | null;
  specialization: string | null;
  start_date: string | null;
  end_date: string | null;
  grade: string | null;
  origin: DocumentProvenance;
  evidence_references: EvidenceReference[];
};

export type DocumentExperienceEntry = {
  id: string;
  organization: string;
  job_title: string;
  start_date: string | null;
  end_date: string | null;
  description: string | null;
  responsibilities: string[];
  technologies: string[];
  achievements: string[];
  origin: DocumentProvenance;
  evidence_references: EvidenceReference[];
};

export type DocumentProjectEntry = {
  id: string;
  title: string;
  description: string | null;
  technologies: string[];
  responsibilities: string[];
  outcomes: string[];
  links: string[];
  origin: DocumentProvenance;
  evidence_references: EvidenceReference[];
};

export type DocumentCertificationEntry = {
  id: string;
  name: string;
  issuer: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  origin: DocumentProvenance;
  evidence_references: EvidenceReference[];
};

export type DocumentAdditionalSection = {
  id: string;
  heading: string;
  section_type: string;
  content_items: string[];
  origin: DocumentProvenance;
};

export type ResumeDocumentData = {
  schema_version: string;
  contact_information: ContactInformationBlock;
  professional_summary: string | null;
  technical_skills: DocumentSkillItem[];
  soft_skills: DocumentTextItem[];
  education: DocumentEducationEntry[];
  work_experience: DocumentExperienceEntry[];
  internships: DocumentExperienceEntry[];
  projects: DocumentProjectEntry[];
  certifications: DocumentCertificationEntry[];
  achievements: DocumentTextItem[];
  publications: DocumentTextItem[];
  languages: DocumentTextItem[];
  additional_sections: DocumentAdditionalSection[];
  section_order: string[];
};

export type OptimizationEvidenceRef = {
  source_section_id: string | null;
  source_entry_id: string | null;
  source_excerpt: string;
};

export type OptimizationRecommendation = {
  id: string;
  optimization_session_id: string;
  category: RecommendationCategory;
  priority: RecommendationPriority;
  target_section_id: string;
  target_entry_id: string | null;
  operation_type: OperationType;
  original_content: string | null;
  suggested_content: string;
  rationale: string;
  candidate_evidence_references: OptimizationEvidenceRef[];
  job_requirement_references: string[];
  factual_claims: string[];
  validation_status: ValidationStatus;
  validation_warnings: string[];
  review_status: ReviewStatus;
  user_edited_content: string | null;
  created_at: string;
  updated_at: string;
};

export type ScoreSnapshotPayload = {
  overall_rolefit_score: number | null;
  scoring_version: string;
  skills_score: number | null;
  experience_score: number | null;
  keyword_score: number | null;
  ats_readability_score: number | null;
  ats_is_provisional: boolean;
  effective_weights: Record<string, number>;
  matched_count: number;
  partial_count: number;
  underrepresented_count: number;
  not_evidenced_count: number;
  note: string | null;
};

export type ScoreComparisonResponse = {
  optimization_session_id: string;
  revision: number;
  baseline: ScoreSnapshotPayload;
  draft: ScoreSnapshotPayload;
  score_delta: number | null;
  component_deltas: Record<string, number | null>;
  warnings: string[];
};

export type OptimizationSession = {
  id: string;
  analysis_id: string;
  resume_id: string;
  candidate_profile_id: string;
  target_role: string;
  company_name: string | null;
  resume_display_name: string;
  profile_changed_since_analysis: boolean;
  source_fingerprint: string;
  baseline_document: ResumeDocumentData;
  current_document: ResumeDocumentData;
  schema_version: string;
  generation_status: string;
  review_status: string;
  provider: string;
  model: string;
  prompt_version: string;
  baseline_score_snapshot: ScoreSnapshotPayload;
  comparison_score_snapshot: ScoreComparisonResponse | null;
  revision: number;
  warnings: string[];
  recommendations: OptimizationRecommendation[];
  created_at: string;
  updated_at: string;
};

export type OptimizationSessionSummary = {
  id: string;
  analysis_id: string;
  resume_id: string;
  target_role: string;
  company_name: string | null;
  resume_display_name: string;
  generation_status: string;
  review_status: string;
  revision: number;
  recommendation_count: number;
  accepted_count: number;
  baseline_overall_score: number | null;
  draft_overall_score: number | null;
  created_at: string;
  updated_at: string;
};

export type OptimizationSessionListResponse = {
  items: OptimizationSessionSummary[];
  total: number;
  limit: number;
  offset: number;
};

export type ResumeVersion = {
  id: string;
  resume_id: string;
  optimization_session_id: string | null;
  analysis_id: string | null;
  version_name: string;
  version_number: number;
  document_data: ResumeDocumentData;
  schema_version: string;
  score_snapshot: ScoreSnapshotPayload | null;
  accepted_recommendation_ids: string[];
  resume_display_name: string | null;
  target_role: string | null;
  company_name: string | null;
  created_at: string;
  updated_at: string;
};

export type ResumeVersionSummary = {
  id: string;
  resume_id: string;
  optimization_session_id: string | null;
  analysis_id: string | null;
  version_name: string;
  version_number: number;
  overall_score: number | null;
  accepted_count: number;
  resume_display_name: string | null;
  target_role: string | null;
  company_name: string | null;
  created_at: string;
  updated_at: string;
};

export type ResumeVersionListResponse = {
  items: ResumeVersionSummary[];
  total: number;
  limit: number;
  offset: number;
};

export async function generateOptimizationSession(
  accessToken: string,
  analysisId: string,
  payload: {
    consent_external_ai: boolean;
    allow_fallback?: boolean;
    focus_note?: string | null;
  },
): Promise<OptimizationSession> {
  return apiRequest(
    `/api/v1/analyses/${encodeURIComponent(analysisId)}/optimizations`,
    (v) => v as OptimizationSession,
    {
      method: "POST",
      accessToken,
      json: payload,
      timeoutMs: 120_000,
    },
  );
}

export async function listOptimizationSessions(
  accessToken: string,
  params: { limit?: number; offset?: number } = {},
): Promise<OptimizationSessionListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set("limit", String(params.limit));
  if (params.offset !== undefined) qs.set("offset", String(params.offset));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest(
    `/api/v1/optimizations${suffix}`,
    (v) => v as OptimizationSessionListResponse,
    { accessToken },
  );
}

export async function getOptimizationSession(
  accessToken: string,
  optimizationId: string,
): Promise<OptimizationSession> {
  return apiRequest(
    `/api/v1/optimizations/${encodeURIComponent(optimizationId)}`,
    (v) => v as OptimizationSession,
    { accessToken },
  );
}

export async function reviewRecommendation(
  accessToken: string,
  optimizationId: string,
  recId: string,
  payload: {
    action: "accept" | "reject" | "edit" | "reset";
    user_edited_content?: string | null;
    expected_revision?: number;
  },
): Promise<OptimizationSession> {
  return apiRequest(
    `/api/v1/optimizations/${encodeURIComponent(optimizationId)}/recommendations/${encodeURIComponent(recId)}`,
    (v) => v as OptimizationSession,
    {
      method: "PATCH",
      accessToken,
      json: payload,
    },
  );
}

export async function regenerateRecommendation(
  accessToken: string,
  optimizationId: string,
  recId: string,
  payload: {
    consent_external_ai: boolean;
    instruction?: string | null;
    expected_revision?: number;
  },
): Promise<OptimizationSession> {
  return apiRequest(
    `/api/v1/optimizations/${encodeURIComponent(optimizationId)}/recommendations/${encodeURIComponent(recId)}/regenerate`,
    (v) => v as OptimizationSession,
    {
      method: "POST",
      accessToken,
      json: payload,
      timeoutMs: 120_000,
    },
  );
}

export async function compareOptimizationScores(
  accessToken: string,
  optimizationId: string,
): Promise<ScoreComparisonResponse> {
  return apiRequest(
    `/api/v1/optimizations/${encodeURIComponent(optimizationId)}/compare`,
    (v) => v as ScoreComparisonResponse,
    {
      method: "POST",
      accessToken,
    },
  );
}

export async function saveResumeVersion(
  accessToken: string,
  optimizationId: string,
  payload: {
    version_name: string;
    expected_revision?: number;
  },
): Promise<ResumeVersion> {
  return apiRequest(
    `/api/v1/optimizations/${encodeURIComponent(optimizationId)}/save-version`,
    (v) => v as ResumeVersion,
    {
      method: "POST",
      accessToken,
      json: payload,
    },
  );
}

export async function listResumeVersions(
  accessToken: string,
  params: { limit?: number; offset?: number } = {},
): Promise<ResumeVersionListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set("limit", String(params.limit));
  if (params.offset !== undefined) qs.set("offset", String(params.offset));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest(
    `/api/v1/resume-versions${suffix}`,
    (v) => v as ResumeVersionListResponse,
    { accessToken },
  );
}

export async function getResumeVersion(
  accessToken: string,
  versionId: string,
): Promise<ResumeVersion> {
  return apiRequest(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}`,
    (v) => v as ResumeVersion,
    { accessToken },
  );
}

export async function deleteResumeVersion(
  accessToken: string,
  versionId: string,
): Promise<void> {
  return apiRequest(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}`,
    () => undefined,
    {
      method: "DELETE",
      accessToken,
    },
  );
}

export function formatOptimizationError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.detail ?? error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unexpected optimization error occurred.";
}
