import { ApiError, apiRequest, getApiBaseUrl } from "@/lib/api-client";
import { type ResumeDocumentData, type ResumeVersion } from "@/services/optimizations";

export type TemplateId = "classic" | "modern" | "graduate";
export type PageSize = "a4" | "letter";
export type FontFamily = "helvetica" | "times" | "calibri" | "georgia";
export type OutputFormat = "pdf" | "docx";

export type MarginsPt = {
  top: number;
  bottom: number;
  left: number;
  right: number;
};

export type FormattingSettings = {
  page_size: PageSize;
  font_family: FontFamily;
  body_font_size: number;
  heading_font_size: number;
  accent_color: string;
  margins: MarginsPt;
  section_spacing_pt: number;
  line_spacing: number;
  show_page_numbers: boolean;
  hidden_sections: string[];
};

export type TemplateMetadata = {
  template_id: TemplateId;
  template_name: string;
  template_version: string;
  description: string;
  recommended_use: string;
  supported_page_sizes: PageSize[];
  supported_font_families: FontFamily[];
  default_font_size: number;
  default_heading_size: number;
  default_accent_color: string;
  default_margins: MarginsPt;
  default_section_spacing: number;
  default_line_spacing: number;
  recommended_section_order: string[];
  supported_customizations: string[];
};

export type ResumeDesign = {
  id: string;
  resume_version_id: string;
  template_id: TemplateId;
  template_version: string;
  formatting_settings: FormattingSettings;
  section_order: string[];
  revision: number;
  created_at: string;
  updated_at: string;
};

export type DocumentValidationResult = {
  valid: boolean;
  errors: string[];
  warnings: string[];
  extracted_char_count: number;
  extracted_word_count: number;
  page_count: number | null;
  preserved_sections: string[];
  missing_expected_terms: string[];
};

export type ReadabilityCheckItem = {
  check: string;
  passed: boolean;
  points: number;
};

export type ReadabilityReport = {
  output_format: OutputFormat;
  scoring_version: string;
  ats_readability_score: number;
  machine_readable_text: boolean;
  recognized_headings: string[];
  content_preservation_passed: boolean;
  page_count: number | null;
  checks: ReadabilityCheckItem[];
  warnings: string[];
  limitations: string[];
  disclaimer: string;
};

export type ResumeExportMetadata = {
  id: string;
  resume_version_id: string;
  resume_design_id: string | null;
  template_id: TemplateId;
  template_version: string;
  output_format: OutputFormat;
  renderer_version: string;
  file_checksum: string;
  file_size: number;
  page_count: number | null;
  validation_status: string;
  validation_result: DocumentValidationResult;
  readability_report: ReadabilityReport;
  created_at: string;
};

export type ExportBinaryResult = {
  blob: Blob;
  filename: string;
  fileSize: number;
  pageCount: number | null;
  readabilityReport: ReadabilityReport | null;
};

export function defaultFormattingFromTemplate(meta: TemplateMetadata): FormattingSettings {
  return {
    page_size: "a4",
    font_family: meta.supported_font_families[0] ?? "helvetica",
    body_font_size: meta.default_font_size,
    heading_font_size: meta.default_heading_size,
    accent_color: meta.default_accent_color,
    margins: { ...meta.default_margins },
    section_spacing_pt: meta.default_section_spacing,
    line_spacing: meta.default_line_spacing,
    show_page_numbers: false,
    hidden_sections: [],
  };
}

export async function listResumeTemplates(accessToken: string): Promise<TemplateMetadata[]> {
  const res = await apiRequest(
    "/api/v1/resume-templates",
    (v) => v as { items: TemplateMetadata[] },
    { accessToken },
  );
  return res.items;
}

export async function getResumeDesign(
  accessToken: string,
  versionId: string,
): Promise<ResumeDesign> {
  return apiRequest(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}/design`,
    (v) => v as ResumeDesign,
    { accessToken },
  );
}

export async function updateResumeDesign(
  accessToken: string,
  versionId: string,
  payload: {
    template_id: TemplateId;
    formatting_settings: FormattingSettings;
    section_order: string[];
    expected_revision?: number;
  },
): Promise<ResumeDesign> {
  return apiRequest(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}/design`,
    (v) => v as ResumeDesign,
    {
      method: "PUT",
      accessToken,
      json: payload,
    },
  );
}

export async function cloneVersionFromBuilder(
  accessToken: string,
  versionId: string,
  payload: {
    version_name: string;
    document_data: ResumeDocumentData;
  },
): Promise<ResumeVersion> {
  return apiRequest(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}/clone-version`,
    (v) => v as ResumeVersion,
    {
      method: "POST",
      accessToken,
      json: payload,
    },
  );
}

export async function listVersionExports(
  accessToken: string,
  versionId: string,
): Promise<{ items: ResumeExportMetadata[]; total: number }> {
  return apiRequest(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}/exports`,
    (v) => v as { items: ResumeExportMetadata[]; total: number },
    { accessToken },
  );
}

export async function fetchPreviewPdfBlob(
  accessToken: string,
  versionId: string,
  payload: {
    template_id?: TemplateId;
    formatting_settings?: FormattingSettings;
    section_order?: string[];
    document_data_override?: ResumeDocumentData;
  },
): Promise<Blob> {
  const url = new URL(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}/preview`,
    getApiBaseUrl(),
  );
  const res = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ ...payload, output_format: "pdf" }),
      signal: AbortSignal.timeout(45_000),
    },
  );
  if (!res.ok) {
    let detail = `Preview generation failed (${res.status}).`;
    try {
      const errJson = (await res.json()) as { error?: { message?: string; code?: string } };
      if (errJson?.error?.message) detail = errJson.error.message;
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(res.status, "preview_failed", detail);
  }
  return res.blob();
}

export async function exportResumeBinary(
  accessToken: string,
  versionId: string,
  payload: {
    output_format: OutputFormat;
    template_id?: TemplateId;
    formatting_settings?: FormattingSettings;
    section_order?: string[];
    document_data_override?: ResumeDocumentData;
  },
): Promise<ExportBinaryResult> {
  const url = new URL(
    `/api/v1/resume-versions/${encodeURIComponent(versionId)}/exports`,
    getApiBaseUrl(),
  );
  const res = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(45_000),
    },
  );
  if (!res.ok) {
    let detail = `Export failed (${res.status}).`;
    try {
      const errJson = (await res.json()) as { error?: { message?: string } };
      if (errJson?.error?.message) detail = errJson.error.message;
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(res.status, "export_failed", detail);
  }

  const blob = await res.blob();
  const filename =
    res.headers.get("X-RoleFit-Export-Filename") || `RoleFit_Resume.${payload.output_format}`;
  const pageHeader = res.headers.get("X-RoleFit-Page-Count");
  const pageCount = pageHeader ? Number.parseInt(pageHeader, 10) : null;
  let readabilityReport: ReadabilityReport | null = null;
  const reportHeader = res.headers.get("X-RoleFit-Readability-Report");
  if (reportHeader) {
    try {
      readabilityReport = JSON.parse(reportHeader) as ReadabilityReport;
    } catch {
      readabilityReport = null;
    }
  }
  return {
    blob,
    filename,
    fileSize: blob.size,
    pageCount: Number.isNaN(pageCount) ? null : pageCount,
    readabilityReport,
  };
}

export function formatBuilderError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.detail ?? error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unexpected document builder error occurred.";
}
