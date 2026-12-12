import { ApiError, apiRequest } from "@/lib/api-client";

export type ProcessingStatus =
  | "uploaded"
  | "processing"
  | "completed"
  | "completed_with_warnings"
  | "failed";

export type ExtractionMethod = "pymupdf" | "python_docx";

export type SectionType =
  | "contact_information"
  | "professional_summary"
  | "career_objective"
  | "technical_skills"
  | "soft_skills"
  | "education"
  | "work_experience"
  | "internships"
  | "projects"
  | "certifications"
  | "achievements"
  | "publications"
  | "languages"
  | "interests"
  | "additional_information"
  | "unclassified";

export type ExtractionWarning = {
  code: string;
  message: string;
  page: number | null;
};

export type DetectedSection = {
  section_type: SectionType;
  heading: string | null;
  content: string;
  page_start: number | null;
  page_end: number | null;
  paragraph_start: number | null;
  paragraph_end: number | null;
  char_start: number;
  char_end: number;
  confidence: number;
};

export type ExtractionMetadata = {
  page_count: number | null;
  empty_pages: number[];
  paragraph_count: number | null;
  table_count: number | null;
  char_count: number;
  word_count: number;
  is_image_only: boolean;
};

export type Resume = {
  id: string;
  original_filename: string;
  display_name: string;
  content_type: string;
  file_size: number;
  checksum: string;
  processing_status: ProcessingStatus;
  processing_error: string | null;
  created_at: string;
  updated_at: string;
};

export type ResumeListResponse = {
  items: Resume[];
  total: number;
  limit: number;
  offset: number;
};

export type ResumeExtraction = {
  resume_id: string;
  processing_status: ProcessingStatus;
  document_metadata: ExtractionMetadata;
  extraction_method: ExtractionMethod;
  parser_version: string;
  raw_text: string;
  normalized_text: string;
  detected_sections: DetectedSection[];
  warnings: ExtractionWarning[];
  created_at: string;
  updated_at: string;
};

export type ResumeDownload = {
  resume_id: string;
  filename: string;
  content_type: string;
  signed_url: string;
  expires_in: number;
};

export type ResumeDeleteResponse = {
  id: string;
  deleted: boolean;
};

const VALID_STATUSES = new Set<ProcessingStatus>([
  "uploaded",
  "processing",
  "completed",
  "completed_with_warnings",
  "failed",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function asString(value: unknown, field: string): string {
  if (typeof value !== "string") throw new Error(`Invalid ${field}`);
  return value;
}

function asNullableString(value: unknown, field: string): string | null {
  if (value === null || value === undefined) return null;
  if (typeof value !== "string") throw new Error(`Invalid ${field}`);
  return value;
}

function asNumber(value: unknown, field: string): number {
  if (typeof value !== "number" || Number.isNaN(value)) throw new Error(`Invalid ${field}`);
  return value;
}

function asNullableNumber(value: unknown, field: string): number | null {
  if (value === null || value === undefined) return null;
  return asNumber(value, field);
}

export function decodeResume(value: unknown): Resume {
  if (!isRecord(value)) throw new Error("Unexpected resume response");
  const status = asString(value.processing_status, "processing_status") as ProcessingStatus;
  if (!VALID_STATUSES.has(status)) throw new Error("Invalid processing_status");

  return {
    id: asString(value.id, "id"),
    original_filename: asString(value.original_filename, "original_filename"),
    display_name: asString(value.display_name, "display_name"),
    content_type: asString(value.content_type, "content_type"),
    file_size: asNumber(value.file_size, "file_size"),
    checksum: asString(value.checksum, "checksum"),
    processing_status: status,
    processing_error: asNullableString(value.processing_error, "processing_error"),
    created_at: asString(value.created_at, "created_at"),
    updated_at: asString(value.updated_at, "updated_at"),
  };
}

export function decodeResumeList(value: unknown): ResumeListResponse {
  if (!isRecord(value) || !Array.isArray(value.items)) {
    throw new Error("Unexpected resume list response");
  }
  return {
    items: value.items.map(decodeResume),
    total: asNumber(value.total, "total"),
    limit: asNumber(value.limit, "limit"),
    offset: asNumber(value.offset, "offset"),
  };
}

function decodeWarning(value: unknown): ExtractionWarning {
  if (!isRecord(value)) throw new Error("Invalid warning");
  return {
    code: asString(value.code, "code"),
    message: asString(value.message, "message"),
    page: asNullableNumber(value.page, "page"),
  };
}

function decodeSection(value: unknown): DetectedSection {
  if (!isRecord(value)) throw new Error("Invalid section");
  return {
    section_type: asString(value.section_type, "section_type") as SectionType,
    heading: asNullableString(value.heading, "heading"),
    content: asString(value.content, "content"),
    page_start: asNullableNumber(value.page_start, "page_start"),
    page_end: asNullableNumber(value.page_end, "page_end"),
    paragraph_start: asNullableNumber(value.paragraph_start, "paragraph_start"),
    paragraph_end: asNullableNumber(value.paragraph_end, "paragraph_end"),
    char_start: asNumber(value.char_start, "char_start"),
    char_end: asNumber(value.char_end, "char_end"),
    confidence: asNumber(value.confidence, "confidence"),
  };
}

function decodeMetadata(value: unknown): ExtractionMetadata {
  if (!isRecord(value)) throw new Error("Invalid document_metadata");
  const emptyPages = Array.isArray(value.empty_pages)
    ? value.empty_pages.map((p) => asNumber(p, "empty_pages[]"))
    : [];
  return {
    page_count: asNullableNumber(value.page_count, "page_count"),
    empty_pages: emptyPages,
    paragraph_count: asNullableNumber(value.paragraph_count, "paragraph_count"),
    table_count: asNullableNumber(value.table_count, "table_count"),
    char_count: asNumber(value.char_count, "char_count"),
    word_count: asNumber(value.word_count, "word_count"),
    is_image_only: Boolean(value.is_image_only),
  };
}

export function decodeResumeExtraction(value: unknown): ResumeExtraction {
  if (!isRecord(value)) throw new Error("Unexpected extraction response");
  const status = asString(value.processing_status, "processing_status") as ProcessingStatus;
  const method = asString(value.extraction_method, "extraction_method") as ExtractionMethod;
  if (!VALID_STATUSES.has(status)) throw new Error("Invalid processing_status");
  if (method !== "pymupdf" && method !== "python_docx") {
    throw new Error("Invalid extraction_method");
  }
  if (!Array.isArray(value.detected_sections) || !Array.isArray(value.warnings)) {
    throw new Error("Invalid extraction arrays");
  }

  return {
    resume_id: asString(value.resume_id, "resume_id"),
    processing_status: status,
    document_metadata: decodeMetadata(value.document_metadata),
    extraction_method: method,
    parser_version: asString(value.parser_version, "parser_version"),
    raw_text: asString(value.raw_text, "raw_text"),
    normalized_text: asString(value.normalized_text, "normalized_text"),
    detected_sections: value.detected_sections.map(decodeSection),
    warnings: value.warnings.map(decodeWarning),
    created_at: asString(value.created_at, "created_at"),
    updated_at: asString(value.updated_at, "updated_at"),
  };
}

function decodeDownload(value: unknown): ResumeDownload {
  if (!isRecord(value)) throw new Error("Unexpected download response");
  return {
    resume_id: asString(value.resume_id, "resume_id"),
    filename: asString(value.filename, "filename"),
    content_type: asString(value.content_type, "content_type"),
    signed_url: asString(value.signed_url, "signed_url"),
    expires_in: asNumber(value.expires_in, "expires_in"),
  };
}

function decodeDelete(value: unknown): ResumeDeleteResponse {
  if (!isRecord(value)) throw new Error("Unexpected delete response");
  return {
    id: asString(value.id, "id"),
    deleted: Boolean(value.deleted),
  };
}

function requireToken(accessToken: string): void {
  if (!accessToken) throw new ApiError(401, "unauthorized", "Sign in to continue.");
}

export function uploadResume(
  accessToken: string,
  params: { file: File; displayName?: string },
  signal?: AbortSignal,
): Promise<Resume> {
  requireToken(accessToken);
  const formData = new FormData();
  formData.append("file", params.file);
  if (params.displayName?.trim()) {
    formData.append("display_name", params.displayName.trim());
  }
  return apiRequest("resumes", decodeResume, {
    method: "POST",
    accessToken,
    formData,
    timeoutMs: 30_000,
    signal,
  });
}

export function listResumes(
  accessToken: string,
  params: { limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<ResumeListResponse> {
  requireToken(accessToken);
  const query = new URLSearchParams();
  if (typeof params.limit === "number") query.set("limit", String(params.limit));
  if (typeof params.offset === "number") query.set("offset", String(params.offset));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest(`resumes${suffix}`, decodeResumeList, { accessToken, signal });
}

export function getResume(
  accessToken: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<Resume> {
  requireToken(accessToken);
  return apiRequest(`resumes/${encodeURIComponent(resumeId)}`, decodeResume, {
    accessToken,
    signal,
  });
}

export function getResumeExtraction(
  accessToken: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<ResumeExtraction> {
  requireToken(accessToken);
  return apiRequest(`resumes/${encodeURIComponent(resumeId)}/extraction`, decodeResumeExtraction, {
    accessToken,
    signal,
  });
}

export function getResumeDownload(
  accessToken: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<ResumeDownload> {
  requireToken(accessToken);
  return apiRequest(`resumes/${encodeURIComponent(resumeId)}/download`, decodeDownload, {
    accessToken,
    signal,
  });
}

export function renameResume(
  accessToken: string,
  resumeId: string,
  displayName: string,
  signal?: AbortSignal,
): Promise<Resume> {
  requireToken(accessToken);
  return apiRequest(`resumes/${encodeURIComponent(resumeId)}`, decodeResume, {
    method: "PATCH",
    accessToken,
    json: { display_name: displayName.trim() },
    signal,
  });
}

export function deleteResume(
  accessToken: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<ResumeDeleteResponse> {
  requireToken(accessToken);
  return apiRequest(`resumes/${encodeURIComponent(resumeId)}`, decodeDelete, {
    method: "DELETE",
    accessToken,
    signal,
  });
}

export function isResumeSelectable(resume: Resume): boolean {
  return (
    resume.processing_status === "completed" ||
    resume.processing_status === "completed_with_warnings"
  );
}

export function isExtractionUsableForAnalysis(extraction: ResumeExtraction): boolean {
  return !extraction.document_metadata.is_image_only && extraction.normalized_text.trim().length > 0;
}

export function formatResumeFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatResumeExtension(contentType: string, filename: string): "PDF" | "DOCX" {
  if (content_type_is_pdf(contentType, filename)) return "PDF";
  return "DOCX";
}

function content_type_is_pdf(contentType: string, filename: string): boolean {
  return contentType === "application/pdf" || filename.toLowerCase().endsWith(".pdf");
}

const ERROR_MESSAGES_BY_CODE: Record<string, string> = {
  empty_file: "The selected file is empty. Choose a valid PDF or DOCX resume.",
  unsupported_file_type: "Unsupported file format. Please upload a PDF (.pdf) or Word (.docx) resume.",
  mime_type_mismatch: "The file contents do not match its extension. Please upload a valid PDF or DOCX.",
  file_too_large: "This resume exceeds the 5 MB size limit. Please upload a smaller file.",
  invalid_pdf_structure: "This file does not appear to be a valid PDF document.",
  password_protected_pdf: "Password-protected PDFs cannot be processed. Please upload an unlocked PDF.",
  empty_document: "No readable text was found in this document.",
  corrupted_document: "This document appears corrupted or unreadable. Try re-exporting it as PDF or DOCX.",
  unsafe_archive: "This DOCX file could not be safely opened.",
  duplicate_resume: "You have already uploaded this exact resume file.",
  resume_not_found: "This resume could not be found or is no longer available.",
  storage_unavailable: "Resume storage is temporarily unavailable. Please try again in a moment.",
  storage_upload_failed: "Could not store your resume file. Please try again.",
  storage_download_failed: "Could not generate a download link. Please try again.",
  storage_delete_failed: "Could not delete the stored resume file. Please try again.",
  database_unavailable: "Database storage is temporarily unavailable. Please try again.",
  database_unconfigured: "Database storage is not configured yet.",
  unauthorized: "Your session has expired. Please sign in again.",
  email_unverified: "Verify your email address before managing resumes.",
};

export function formatResumeError(error: unknown): string {
  if (error instanceof DOMException && error.name === "AbortError") {
    return "The request was cancelled.";
  }
  if (error instanceof ApiError) {
    if (error.code && error.code in ERROR_MESSAGES_BY_CODE) {
      return ERROR_MESSAGES_BY_CODE[error.code];
    }
    if (error.status === 401) return ERROR_MESSAGES_BY_CODE.unauthorized;
    if (error.status === 413) return ERROR_MESSAGES_BY_CODE.file_too_large;
    if (error.status === 409) return ERROR_MESSAGES_BY_CODE.duplicate_resume;
    if (error.status === 404) return ERROR_MESSAGES_BY_CODE.resume_not_found;
    if (error.detail) return error.detail;
    return "Could not complete the resume request. Please try again.";
  }
  if (error instanceof Error && error.name === "TimeoutError") {
    return "The request timed out. Please check your connection and try again.";
  }
  return "Unable to reach the RoleFit API. Check your connection and try again.";
}
