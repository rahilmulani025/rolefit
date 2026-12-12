import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import { ApiError } from "@/lib/api-client";
import {
  decodeResume,
  decodeResumeExtraction,
  decodeResumeList,
  deleteResume,
  formatResumeError,
  formatResumeFileSize,
  getResumeDownload,
  isExtractionUsableForAnalysis,
  isResumeSelectable,
  listResumes,
  renameResume,
  uploadResume,
} from "@/services/resumes";

const originalFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = originalFetch;
  delete process.env.NEXT_PUBLIC_API_BASE_URL;
});

function sampleResumePayload(overrides: Record<string, unknown> = {}) {
  return {
    id: "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
    original_filename: "jordan_resume.pdf",
    display_name: "Jordan Resume",
    content_type: "application/pdf",
    file_size: 84210,
    checksum: "abc123",
    processing_status: "completed",
    processing_error: null,
    created_at: "2026-12-12T12:00:00Z",
    updated_at: "2026-12-12T12:00:00Z",
    ...overrides,
  };
}

describe("resume service decoders and helpers", () => {
  it("decodes resume, list, and extraction payloads", () => {
    const resume = decodeResume(sampleResumePayload());
    assert.equal(resume.display_name, "Jordan Resume");
    assert.equal(isResumeSelectable(resume), true);

    const list = decodeResumeList({
      items: [sampleResumePayload()],
      total: 1,
      limit: 10,
      offset: 0,
    });
    assert.equal(list.items.length, 1);
    assert.equal(list.total, 1);

    const extraction = decodeResumeExtraction({
      resume_id: resume.id,
      processing_status: "completed_with_warnings",
      document_metadata: {
        page_count: 1,
        empty_pages: [],
        paragraph_count: null,
        table_count: null,
        char_count: 120,
        word_count: 20,
        is_image_only: false,
      },
      extraction_method: "pymupdf",
      parser_version: "m3-pymupdf-1.0",
      raw_text: "Skills\nPython",
      normalized_text: "Skills\nPython",
      detected_sections: [
        {
          section_type: "technical_skills",
          heading: "Skills",
          content: "Python",
          page_start: 1,
          page_end: 1,
          paragraph_start: null,
          paragraph_end: null,
          char_start: 0,
          char_end: 13,
          confidence: 0.95,
        },
      ],
      warnings: [],
      created_at: "2026-12-12T12:00:00Z",
      updated_at: "2026-12-12T12:00:00Z",
    });
    assert.equal(isExtractionUsableForAnalysis(extraction), true);

    const imageOnlyExtraction = {
      ...extraction,
      document_metadata: { ...extraction.document_metadata, is_image_only: true },
      normalized_text: "",
    };
    assert.equal(isExtractionUsableForAnalysis(imageOnlyExtraction), false);
  });

  it("maps backend error codes and file sizes cleanly", () => {
    assert.equal(formatResumeFileSize(512), "512 B");
    assert.equal(formatResumeFileSize(2048), "2.0 KB");
    assert.match(formatResumeError(new ApiError(409, "duplicate_resume")), /already uploaded/i);
    assert.match(
      formatResumeError(new ApiError(422, "password_protected_pdf")),
      /Password-protected/i,
    );
    assert.match(formatResumeError(new ApiError(401)), /session has expired/i);
  });

  it("sends multipart upload, list, rename, download, and delete requests", async () => {
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000/api/v1";
    const calls: Array<{ url: string; method: string; contentType: string | null }> = [];

    globalThis.fetch = (async (input: URL | RequestInfo, init?: RequestInit) => {
      const url = input.toString();
      const headers = new Headers(init?.headers);
      calls.push({
        url,
        method: init?.method ?? "GET",
        contentType: headers.get("Content-Type"),
      });

      if (url.endsWith("/resumes") && init?.method === "POST") {
        return new Response(JSON.stringify(sampleResumePayload()), { status: 201 });
      }
      if (url.includes("/resumes?limit=10&offset=0")) {
        return new Response(
          JSON.stringify({ items: [sampleResumePayload()], total: 1, limit: 10, offset: 0 }),
          { status: 200 },
        );
      }
      if (url.endsWith("/download")) {
        return new Response(
          JSON.stringify({
            resume_id: "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
            filename: "jordan_resume.pdf",
            content_type: "application/pdf",
            signed_url: "https://example.supabase.co/storage/v1/object/sign/resumes/x",
            expires_in: 120,
          }),
          { status: 200 },
        );
      }
      if (init?.method === "PATCH") {
        return new Response(
          JSON.stringify(sampleResumePayload({ display_name: "Updated Name" })),
          { status: 200 },
        );
      }
      if (init?.method === "DELETE") {
        return new Response(
          JSON.stringify({ id: "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12", deleted: true }),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 404 });
    }) as typeof fetch;

    const file = new File([new Uint8Array([37, 80, 68, 70])], "jordan.pdf", {
      type: "application/pdf",
    });
    const uploaded = await uploadResume("tok-123", { file, displayName: "Jordan Resume" });
    assert.equal(uploaded.id, "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12");
    assert.equal(calls[0].contentType, null); // Browser sets multipart boundary

    const listed = await listResumes("tok-123", { limit: 10, offset: 0 });
    assert.equal(listed.total, 1);

    const renamed = await renameResume("tok-123", uploaded.id, "Updated Name");
    assert.equal(renamed.display_name, "Updated Name");

    const dl = await getResumeDownload("tok-123", uploaded.id);
    assert.equal(dl.expires_in, 120);

    const del = await deleteResume("tok-123", uploaded.id);
    assert.equal(del.deleted, true);
  });
});
