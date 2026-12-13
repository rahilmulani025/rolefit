import { ApiError, apiRequest } from "@/lib/api-client";

export type EntryOrigin = "ai_extracted" | "user_added" | "user_corrected";
export type ReviewStatus = "needs_review" | "corrected" | "confirmed";
export type GenerationStatus = "completed" | "completed_with_warnings" | "failed";

export type EvidenceReference = {
  source_section_id: string | null;
  source_page: number | null;
  source_paragraph: number | null;
  source_excerpt: string;
};

export type TechnicalSkill = {
  name: string;
  category: string | null;
  origin: EntryOrigin;
  evidence_references: EvidenceReference[];
};

export type EducationEntry = {
  institution: string;
  degree: string | null;
  specialization: string | null;
  start_date: string | null;
  end_date: string | null;
  grade: string | null;
  origin: EntryOrigin;
  evidence_references: EvidenceReference[];
};

export type ExperienceEntry = {
  organization: string;
  job_title: string;
  start_date: string | null;
  end_date: string | null;
  description: string | null;
  responsibilities: string[];
  technologies: string[];
  achievements: string[];
  origin: EntryOrigin;
  evidence_references: EvidenceReference[];
};

export type ProjectEntry = {
  title: string;
  description: string | null;
  technologies: string[];
  responsibilities: string[];
  outcomes: string[];
  links: string[];
  origin: EntryOrigin;
  evidence_references: EvidenceReference[];
};

export type CertificationEntry = {
  name: string;
  issuer: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  origin: EntryOrigin;
  evidence_references: EvidenceReference[];
};

export type CandidateProfileWarning = {
  code: string;
  message: string;
  section: string | null;
};

export type CandidateProfileData = {
  schema_version: string;
  professional_summary: string | null;
  technical_skills: TechnicalSkill[];
  soft_skills: string[];
  education: EducationEntry[];
  work_experience: ExperienceEntry[];
  internships: ExperienceEntry[];
  projects: ProjectEntry[];
  certifications: CertificationEntry[];
  achievements: string[];
  publications: string[];
  languages: string[];
  additional_information: string[];
  warnings: CandidateProfileWarning[];
};

export type CandidateProfile = {
  id: string;
  resume_id: string;
  schema_version: string;
  profile_data: CandidateProfileData;
  original_ai_profile_data: CandidateProfileData;
  pending_ai_profile_data: CandidateProfileData | null;
  review_status: ReviewStatus;
  generation_status: GenerationStatus;
  provider: string;
  model: string;
  prompt_version: string;
  source_checksum: string;
  created_at: string;
  updated_at: string;
  confirmed_at: string | null;
};

export type AICapabilityStatus = {
  available: boolean;
  primary_provider: string | null;
  fallback_available: boolean;
  fallback_provider: string | null;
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

function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function asOrigin(value: unknown): EntryOrigin {
  if (value === "user_added" || value === "user_corrected") return value;
  return "ai_extracted";
}

function decodeEvidence(value: unknown): EvidenceReference[] {
  if (!Array.isArray(value)) return [];
  return value.filter(isRecord).map((ref) => ({
    source_section_id: asNullableString(ref.source_section_id),
    source_page: asNullableNumber(ref.source_page),
    source_paragraph: asNullableNumber(ref.source_paragraph),
    source_excerpt: asString(ref.source_excerpt),
  }));
}

export function decodeCandidateProfileData(value: unknown): CandidateProfileData {
  if (!isRecord(value)) throw new Error("Unexpected candidate profile data");
  return {
    schema_version: asString(value.schema_version, "1.0"),
    professional_summary: asNullableString(value.professional_summary),
    technical_skills: Array.isArray(value.technical_skills)
      ? value.technical_skills.filter(isRecord).map((s) => ({
          name: asString(s.name),
          category: asNullableString(s.category),
          origin: asOrigin(s.origin),
          evidence_references: decodeEvidence(s.evidence_references),
        }))
      : [],
    soft_skills: asStringArray(value.soft_skills),
    education: Array.isArray(value.education)
      ? value.education.filter(isRecord).map((e) => ({
          institution: asString(e.institution),
          degree: asNullableString(e.degree),
          specialization: asNullableString(e.specialization),
          start_date: asNullableString(e.start_date),
          end_date: asNullableString(e.end_date),
          grade: asNullableString(e.grade),
          origin: asOrigin(e.origin),
          evidence_references: decodeEvidence(e.evidence_references),
        }))
      : [],
    work_experience: Array.isArray(value.work_experience)
      ? value.work_experience.filter(isRecord).map((exp) => ({
          organization: asString(exp.organization),
          job_title: asString(exp.job_title),
          start_date: asNullableString(exp.start_date),
          end_date: asNullableString(exp.end_date),
          description: asNullableString(exp.description),
          responsibilities: asStringArray(exp.responsibilities),
          technologies: asStringArray(exp.technologies),
          achievements: asStringArray(exp.achievements),
          origin: asOrigin(exp.origin),
          evidence_references: decodeEvidence(exp.evidence_references),
        }))
      : [],
    internships: Array.isArray(value.internships)
      ? value.internships.filter(isRecord).map((exp) => ({
          organization: asString(exp.organization),
          job_title: asString(exp.job_title),
          start_date: asNullableString(exp.start_date),
          end_date: asNullableString(exp.end_date),
          description: asNullableString(exp.description),
          responsibilities: asStringArray(exp.responsibilities),
          technologies: asStringArray(exp.technologies),
          achievements: asStringArray(exp.achievements),
          origin: asOrigin(exp.origin),
          evidence_references: decodeEvidence(exp.evidence_references),
        }))
      : [],
    projects: Array.isArray(value.projects)
      ? value.projects.filter(isRecord).map((p) => ({
          title: asString(p.title),
          description: asNullableString(p.description),
          technologies: asStringArray(p.technologies),
          responsibilities: asStringArray(p.responsibilities),
          outcomes: asStringArray(p.outcomes),
          links: asStringArray(p.links),
          origin: asOrigin(p.origin),
          evidence_references: decodeEvidence(p.evidence_references),
        }))
      : [],
    certifications: Array.isArray(value.certifications)
      ? value.certifications.filter(isRecord).map((c) => ({
          name: asString(c.name),
          issuer: asNullableString(c.issuer),
          issue_date: asNullableString(c.issue_date),
          expiry_date: asNullableString(c.expiry_date),
          origin: asOrigin(c.origin),
          evidence_references: decodeEvidence(c.evidence_references),
        }))
      : [],
    achievements: asStringArray(value.achievements),
    publications: asStringArray(value.publications),
    languages: asStringArray(value.languages),
    additional_information: asStringArray(value.additional_information),
    warnings: Array.isArray(value.warnings)
      ? value.warnings.filter(isRecord).map((w) => ({
          code: asString(w.code),
          message: asString(w.message),
          section: asNullableString(w.section),
        }))
      : [],
  };
}

export function decodeCandidateProfile(value: unknown): CandidateProfile {
  if (!isRecord(value)) throw new Error("Unexpected candidate profile response");
  return {
    id: asString(value.id),
    resume_id: asString(value.resume_id),
    schema_version: asString(value.schema_version, "1.0"),
    profile_data: decodeCandidateProfileData(value.profile_data),
    original_ai_profile_data: decodeCandidateProfileData(value.original_ai_profile_data),
    pending_ai_profile_data: value.pending_ai_profile_data
      ? decodeCandidateProfileData(value.pending_ai_profile_data)
      : null,
    review_status: (value.review_status as ReviewStatus) ?? "needs_review",
    generation_status: (value.generation_status as GenerationStatus) ?? "completed",
    provider: asString(value.provider),
    model: asString(value.model),
    prompt_version: asString(value.prompt_version),
    source_checksum: asString(value.source_checksum),
    created_at: asString(value.created_at),
    updated_at: asString(value.updated_at),
    confirmed_at: asNullableString(value.confirmed_at),
  };
}

function decodeCapabilities(value: unknown): AICapabilityStatus {
  if (!isRecord(value)) throw new Error("Unexpected AI capability response");
  return {
    available: Boolean(value.available),
    primary_provider: asNullableString(value.primary_provider),
    fallback_available: Boolean(value.fallback_available),
    fallback_provider: asNullableString(value.fallback_provider),
  };
}

function requireToken(accessToken: string): void {
  if (!accessToken) throw new ApiError(401, "unauthorized", "Sign in to continue.");
}

export function getAICapabilities(
  accessToken: string,
  signal?: AbortSignal,
): Promise<AICapabilityStatus> {
  requireToken(accessToken);
  return apiRequest("ai/capabilities", decodeCapabilities, { accessToken, signal });
}

export function generateCandidateProfile(
  accessToken: string,
  resumeId: string,
  options: { consentExternalAi: boolean; allowFallback?: boolean },
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `resumes/${encodeURIComponent(resumeId)}/candidate-profile/generate`,
    decodeCandidateProfile,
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

export function getCandidateProfileForResume(
  accessToken: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `resumes/${encodeURIComponent(resumeId)}/candidate-profile`,
    decodeCandidateProfile,
    { accessToken, signal },
  );
}

export function getCandidateProfile(
  accessToken: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `candidate-profiles/${encodeURIComponent(profileId)}`,
    decodeCandidateProfile,
    { accessToken, signal },
  );
}

export function updateCandidateProfile(
  accessToken: string,
  profileId: string,
  profileData: CandidateProfileData,
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `candidate-profiles/${encodeURIComponent(profileId)}`,
    decodeCandidateProfile,
    {
      method: "PATCH",
      accessToken,
      json: { profile_data: profileData },
      signal,
    },
  );
}

export function confirmCandidateProfile(
  accessToken: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `candidate-profiles/${encodeURIComponent(profileId)}/confirm`,
    decodeCandidateProfile,
    {
      method: "POST",
      accessToken,
      signal,
    },
  );
}

export function regenerateCandidateProfile(
  accessToken: string,
  profileId: string,
  options: { consentExternalAi: boolean; allowFallback?: boolean },
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `candidate-profiles/${encodeURIComponent(profileId)}/regenerate`,
    decodeCandidateProfile,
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

export function acceptPendingRegeneration(
  accessToken: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<CandidateProfile> {
  requireToken(accessToken);
  return apiRequest(
    `candidate-profiles/${encodeURIComponent(profileId)}/accept-regeneration`,
    decodeCandidateProfile,
    {
      method: "POST",
      accessToken,
      signal,
    },
  );
}

const AI_ERROR_MESSAGES: Record<string, string> = {
  ai_not_configured: "AI candidate profile generation is not configured on the server.",
  ai_invalid_credentials: "AI provider credentials are invalid or unauthorized.",
  ai_model_unavailable: "The configured AI model is currently unavailable.",
  ai_rate_limited: "AI provider rate limit reached. Please wait a moment and try again.",
  ai_timeout: "AI generation timed out. Please try again.",
  ai_provider_unavailable: "The AI provider is temporarily unavailable. Please try again.",
  ai_invalid_response: "The AI provider returned an unexpected response. Please try again.",
  ai_input_too_large: "This resume exceeds the maximum length for AI processing.",
  ai_consent_required: "Please confirm external AI processing before generating a profile.",
  unusable_resume_extraction:
    "No usable text was extracted from this resume. Upload a text-based PDF or DOCX.",
  generation_in_progress: "Profile generation is already running for this resume.",
  candidate_profile_not_found: "No candidate profile has been generated for this resume yet.",
  unauthorized: "Your session has expired. Please sign in again.",
};

export function formatCandidateProfileError(error: unknown): string {
  if (error instanceof DOMException && error.name === "AbortError") {
    return "The request was cancelled.";
  }
  if (error instanceof ApiError) {
    if (error.code && error.code in AI_ERROR_MESSAGES) {
      return AI_ERROR_MESSAGES[error.code];
    }
    if (error.status === 401) return AI_ERROR_MESSAGES.unauthorized;
    if (error.detail) return error.detail;
    return "Could not complete the candidate profile request.";
  }
  if (error instanceof Error && error.name === "TimeoutError") {
    return "AI generation timed out. Please try again.";
  }
  return "Unable to reach the RoleFit API. Check your connection and try again.";
}
