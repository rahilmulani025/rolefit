# API contracts

The local API is served at `http://localhost:8000`.

## Implemented in M0

| Method and path | Success response |
| --- | --- |
| `GET /health` | `200 {"status":"ok"}` |
| `GET /api/v1/health` | `200 {"status":"ok"}` |
| `GET /api/v1/info` | `200 {"name":"RoleFit","api_version":"v1","environment":"development"}` |

Health is a process liveness check. The metadata response reports the configured environment. Accepted values are `development`, `test`, `staging`, and `production`.

API errors use `{"error":{"code":"not_found","message":"Not Found"}}` for a missing path and the same shape for other application errors. Request validation failures return `422` with code `validation_error`. Unhandled errors return `500` with code `internal_server_error`. CORS preflights are handled by the transport middleware. Swagger UI, ReDoc, and OpenAPI JSON are available in development at `/docs`, `/redoc`, and `/openapi.json`.

## M2 account and readiness endpoints

| Method and path | Success response |
| --- | --- |
| `GET /api/v1/ready` | `200 {"status":"ok"}` when the profile schema is reachable. |
| `GET /api/v1/auth/me` | `200 {"id":"<uuid>","email":"<verified account email>"}`. |
| `GET /api/v1/profile` | Current user's profile. Creates it idempotently on first access. |
| `PATCH /api/v1/profile` | Updated current-user profile, returned after committing the transaction. |

The account routes require `Authorization: Bearer <Supabase access token>` and send private, non-cacheable responses. The profile shape contains `id`, nullable `full_name`, nullable `career_stage`, `created_at`, and `updated_at`. A PATCH accepts one or both of `full_name` and `career_stage`. A null career stage clears it. Identity, email, timestamps, empty updates, and unknown values are rejected with `422`.

Missing or invalid credentials return `401 unauthorized` with a Bearer challenge. Unverified email returns `403 email_unverified`. Missing or unavailable Auth or PostgreSQL configuration returns `503` with a stable error code and a generic message. Readiness checks PostgreSQL and the profile schema. Public liveness continues to report process health independently.

## M3 resume processing endpoints

All `/api/v1/resumes` endpoints require `Authorization: Bearer <Supabase access token>` and return `Cache-Control: private, no-store`. Users can only access, rename, download, or delete their own resumes; non-owned or missing IDs return `404 resume_not_found`.

| Method and path | Request / Query | Success response |
| --- | --- | --- |
| `POST /api/v1/resumes` | `multipart/form-data`: `file` (PDF or DOCX, <= 5 MB), optional `display_name` | `201` `ResumeResponse` |
| `GET /api/v1/resumes` | `limit` (1–100, default 20), `offset` (>= 0, default 0) | `200` `ResumeListResponse` |
| `GET /api/v1/resumes/{resume_id}` | — | `200` `ResumeResponse` |
| `GET /api/v1/resumes/{resume_id}/extraction` | — | `200` `ResumeExtractionResponse` |
| `GET /api/v1/resumes/{resume_id}/download` | — | `200` `ResumeDownloadResponse` (signed URL, 120s TTL) |
| `PATCH /api/v1/resumes/{resume_id}` | JSON `{"display_name": "<1..150 chars>"}` | `200` `ResumeResponse` |
| `DELETE /api/v1/resumes/{resume_id}` | — | `200` `{"id": "<uuid>", "deleted": true}` |

### Processing states & error codes
- **`processing_status`**: `uploaded`, `processing`, `completed`, `completed_with_warnings`, `failed`.
- **Upload validation errors**: `422 empty_file`, `422 unsupported_file_type`, `422 mime_type_mismatch`, `413 file_too_large`, `422 invalid_pdf_structure`, `422 password_protected_pdf`, `422 empty_document`, `422 corrupted_document`, `422 unsafe_archive`, `409 duplicate_resume`.

### Synthetic documentation examples

> **Note:** The payloads below are synthetic examples for frontend integration reference.

#### `POST /api/v1/resumes` (`201 Created`)
```json
{
  "id": "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
  "original_filename": "jordan_resume.pdf",
  "display_name": "jordan resume",
  "content_type": "application/pdf",
  "file_size": 84210,
  "checksum": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "processing_status": "completed",
  "processing_error": null,
  "created_at": "2026-12-12T12:00:00Z",
  "updated_at": "2026-12-12T12:00:00Z"
}
```

#### `GET /api/v1/resumes/{resume_id}/extraction` (`200 OK`)
```json
{
  "resume_id": "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
  "processing_status": "completed",
  "document_metadata": {
    "page_count": 1,
    "empty_pages": [],
    "paragraph_count": null,
    "table_count": null,
    "char_count": 640,
    "word_count": 92,
    "is_image_only": false
  },
  "extraction_method": "pymupdf",
  "parser_version": "m3-pymupdf-1.0",
  "raw_text": "Jordan Candidate\nSummary\nSoftware graduate...",
  "normalized_text": "Jordan Candidate\nSummary\nSoftware graduate...",
  "detected_sections": [
    {
      "section_type": "professional_summary",
      "heading": "Summary",
      "content": "Software graduate...",
      "page_start": 1,
      "page_end": 1,
      "paragraph_start": null,
      "paragraph_end": null,
      "char_start": 17,
      "char_end": 43,
      "confidence": 0.95
    }
  ],
  "warnings": [],
  "created_at": "2026-12-12T12:00:00Z",
  "updated_at": "2026-12-12T12:00:00Z"
}
```

#### `GET /api/v1/resumes/{resume_id}/download` (`200 OK`)
```json
{
  "resume_id": "5b7c2d64-3d91-4d86-9f6e-2f4c1a0e8b12",
  "filename": "jordan_resume.pdf",
  "content_type": "application/pdf",
  "signed_url": "https://<project>.supabase.co/storage/v1/object/sign/resumes/...",
  "expires_in": 120
}
```

## M4 AI capability and candidate profile endpoints

All M4 endpoints require `Authorization: Bearer <Supabase access token>`, enforce user ownership, and return `Cache-Control: private, no-store`.

| Method and path | Request / Notes | Success response |
| --- | --- | --- |
| `GET /api/v1/ai/capabilities` | Safe availability check (no credentials exposed) | `200 {"available": true, "primary_provider": "groq", "fallback_available": false, "fallback_provider": null}` |
| `POST /api/v1/resumes/{resume_id}/candidate-profile/generate` | JSON `{"consent_external_ai": true, "allow_fallback": false}` (returns cached profile if checksum/schema/prompt/model match) | `200 CandidateProfileResponse` |
| `GET /api/v1/resumes/{resume_id}/candidate-profile` | Retrieve generated profile for resume | `200 CandidateProfileResponse` or `404 candidate_profile_not_found` |
| `GET /api/v1/candidate-profiles/{profile_id}` | Retrieve profile by ID | `200 CandidateProfileResponse` |
| `PATCH /api/v1/candidate-profiles/{profile_id}` | JSON `{"profile_data": CandidateProfileData}`; sets `review_status = "corrected"` | `200 CandidateProfileResponse` |
| `POST /api/v1/candidate-profiles/{profile_id}/confirm` | Marks profile `review_status = "confirmed"` with `confirmed_at` | `200 CandidateProfileResponse` |
| `POST /api/v1/candidate-profiles/{profile_id}/regenerate` | Forces fresh AI extraction; preserves reviewed `profile_data` in `pending_ai_profile_data` | `200 CandidateProfileResponse` |
| `POST /api/v1/candidate-profiles/{profile_id}/accept-regeneration` | Promotes `pending_ai_profile_data` to active `profile_data` | `200 CandidateProfileResponse` |

### AI error codes
- `422 ai_consent_required`, `422 unusable_resume_extraction`, `422 ai_input_too_large`, `409 generation_in_progress`, `429 ai_rate_limited`, `504 ai_timeout`, `502 ai_invalid_response`, `503 ai_not_configured`, `503 ai_invalid_credentials`, `503 ai_model_unavailable`, `503 ai_provider_unavailable`.

## M5 job analysis and deterministic scoring endpoints

All M5 endpoints require `Authorization: Bearer <Supabase access token>`, enforce user ownership, and return `Cache-Control: private, no-store`.

| Method and path | Request / Query | Success response |
| --- | --- | --- |
| `POST /api/v1/analyses` | JSON `AnalysisCreateRequest` (`resume_id`, `role_title`, optional `company_name`/`location`, `job_description` 40–32k chars, `consent_external_ai: true`) | `201 AnalysisResponse` (returns cached analysis when fingerprint matches) |
| `GET /api/v1/analyses` | `limit` (1–100, default 20), `offset` (>= 0, default 0) | `200 AnalysisListResponse` |
| `GET /api/v1/analyses/{analysis_id}` | — | `200 AnalysisResponse` or `404 analysis_not_found` |
| `DELETE /api/v1/analyses/{analysis_id}` | — | `200 {"id": "<uuid>", "deleted": true}` |
| `POST /api/v1/analyses/{analysis_id}/reanalyze` | JSON `{"consent_external_ai": true, "allow_fallback": false}` | `200 AnalysisResponse` |

### Analysis error codes
- `422 candidate_profile_required`, `422 candidate_profile_not_confirmed`, `422 unusable_resume_extraction`, `422 ai_consent_required`, `409 analysis_in_progress`, `404 analysis_not_found`.

## Planned endpoints

The paths below are proposals for their respective milestones.

| Area | Candidate operations |
| --- | --- |
| Optimization and exports | `POST /api/v1/analyses/{id}/suggestions`, `PATCH /api/v1/suggestions/{id}`, `POST /api/v1/resume-versions/{id}/exports` |
| Interview practice | `POST /api/v1/interviews`, `POST /api/v1/interviews/{id}/answers`, `GET /api/v1/interviews/{id}/report` |
