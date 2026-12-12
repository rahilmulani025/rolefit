import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import { ApiError } from "@/lib/api-client";
import {
  createAnalysis,
  decodeAnalysis,
  decodeAnalysisList,
  deleteAnalysis,
  formatAnalysisError,
  formatInterpretationLabel,
  listAnalyses,
} from "@/services/analyses";

const originalFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = originalFetch;
  delete process.env.NEXT_PUBLIC_API_BASE_URL;
});

function sampleAnalysisPayload() {
  return {
    id: "7a4e1c20-2e3b-4c5d-8a1f-112233445566",
    resume_id: "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
    resume_display_name: "Taylor Resume",
    candidate_profile_id: "6c8d3e75-4e02-4f97-9a2b-334455667788",
    target_job: {
      id: "8b5f2d31-3f4c-4d6e-9b2a-223344556677",
      role_title: "Junior Backend Engineer",
      company_name: "Example Lab",
      location: "Remote",
    },
    analysis_status: "completed",
    matching_version: "rolefit_match_v1",
    scoring_version: "rolefit_score_v1",
    overall_score: 76.5,
    interpretation: "good_alignment",
    component_scores: {
      skills: 80,
      experience: 75,
      keywords: 70,
      ats_readability: 80,
    },
    default_weights: { skills: 0.4, experience: 0.25, keywords: 0.2, ats_readability: 0.15 },
    effective_weights: { skills: 0.4, experience: 0.25, keywords: 0.2, ats_readability: 0.15 },
    assessment_coverage: { assessed_components: ["skills", "experience", "keywords", "ats_readability"] },
    requirements: {
      schema_version: "1.0",
      job_title: "Junior Backend Engineer",
      company_name: "Example Lab",
      seniority: null,
      employment_type: null,
      required_technical_skills: [],
      preferred_technical_skills: [],
      required_soft_skills: [],
      preferred_soft_skills: [],
      minimum_experience_years: null,
      experience_requirements: [],
      education_requirements: [],
      certifications: [],
      responsibilities: [],
      domain_knowledge: [],
      relevant_keywords: ["Python"],
      other_requirements: [],
      warnings: [],
    },
    match_results: [],
    gap_analysis: {},
    improvement_opportunities: [],
    warnings: [],
    created_at: "2026-12-12T12:00:00Z",
    updated_at: "2026-12-12T12:00:00Z",
  };
}

describe("analyses service", () => {
  it("decodes analysis responses and formats interpretation labels and errors", () => {
    const decoded = decodeAnalysis(sampleAnalysisPayload());
    assert.equal(decoded.overall_score, 76.5);
    assert.equal(decoded.target_job.role_title, "Junior Backend Engineer");

    const list = decodeAnalysisList({
      items: [
        {
          id: decoded.id,
          resume_id: decoded.resume_id,
          resume_display_name: "Taylor Resume",
          role_title: "Junior Backend Engineer",
          company_name: "Example Lab",
          analysis_status: "completed",
          overall_score: 76.5,
          interpretation: "good_alignment",
          created_at: "2026-12-12T12:00:00Z",
        },
      ],
      total: 1,
      limit: 10,
      offset: 0,
    });
    assert.equal(list.total, 1);

    assert.equal(formatInterpretationLabel("strong_alignment"), "Strong alignment (85–100)");
    assert.equal(formatInterpretationLabel("insufficient_evidence"), "Insufficient evidence");
    assert.match(
      formatAnalysisError(new ApiError(422, "candidate_profile_not_confirmed")),
      /confirm your candidate profile/i,
    );
  });

  it("calls create, list, and delete endpoints with bearer token", async () => {
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000/api/v1";
    globalThis.fetch = (async (input: URL | RequestInfo, init?: RequestInit) => {
      const url = input.toString();
      if (url.endsWith("/analyses") && init?.method === "POST") {
        return new Response(JSON.stringify(sampleAnalysisPayload()), { status: 201 });
      }
      if (url.includes("/analyses?limit=10&offset=0")) {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: "7a4e1c20-2e3b-4c5d-8a1f-112233445566",
                resume_id: "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
                resume_display_name: "Taylor Resume",
                role_title: "Junior Backend Engineer",
                company_name: "Example Lab",
                analysis_status: "completed",
                overall_score: 76.5,
                interpretation: "good_alignment",
                created_at: "2026-12-12T12:00:00Z",
              },
            ],
            total: 1,
            limit: 10,
            offset: 0,
          }),
          { status: 200 },
        );
      }
      if (init?.method === "DELETE") {
        return new Response(
          JSON.stringify({ id: "7a4e1c20-2e3b-4c5d-8a1f-112233445566", deleted: true }),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 404 });
    }) as typeof fetch;

    const created = await createAnalysis("tok", {
      resume_id: "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
      role_title: "Junior Backend Engineer",
      job_description: "Python backend role with FastAPI and PostgreSQL requirements.",
      consent_external_ai: true,
    });
    assert.equal(created.overall_score, 76.5);

    const listed = await listAnalyses("tok", { limit: 10, offset: 0 });
    assert.equal(listed.items.length, 1);

    const deleted = await deleteAnalysis("tok", created.id);
    assert.equal(deleted.deleted, true);
  });
});
