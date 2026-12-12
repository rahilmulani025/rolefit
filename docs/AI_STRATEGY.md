# AI strategy

AI capabilities are implemented server-side starting in Milestone 4.

## Provider architecture and model selection

- **Primary provider**: **Groq** (`openai/gpt-oss-120b`), selected after querying the configured Groq account's active models (`models.list()`). It provides low-latency (~2.7s in smoke testing) structured JSON extraction with strong technical-resume comprehension.
- **Alternative provider**: **Gemini** (`gemini-3.5-flash`), selected after live verification showed `gemini-2.5-flash` and `gemini-2.5-flash-lite` returned `404` for new users on the configured account while `gemini-3.5-flash` succeeded (~35.6s in smoke testing).
- **Fallback and retries**:
  - `AI_FALLBACK_ENABLED=false` by default; automatic cross-provider switching is disabled unless explicitly enabled in settings **and** consented to per request (`allow_fallback=true`).
  - `AIService` applies bounded retries (`AI_MAX_RETRIES=2`) with exponential backoff for transient errors (`ai_rate_limited`, `ai_timeout`, `ai_provider_unavailable`, `ai_invalid_response`) within a total operation deadline (`AI_TIMEOUT_SECONDS=60`).
  - Authentication (`ai_invalid_credentials`), model (`ai_model_unavailable`), configuration (`ai_not_configured`), and oversized-input (`ai_input_too_large`) errors never retry.

## Structured generation and prompt versioning

- Prompts are version-controlled under `backend/app/ai/prompts/`:
  - `candidate_profile_extraction_v1` (M4)
  - `job_description_extraction_v1` (M5 — extracts grounded required/preferred/contextual requirements with `alternatives` and never infers `min_years` unless stated)
  - `candidate_job_matching_v1` (M5 — bounded semantic matching for requirements unresolved by deterministic exact/alias/fuzzy rules; all semantic excerpts are validated against candidate records)
- Both adapters pass the target JSON schema (`CandidateProfileData`, `SCHEMA_VERSION="1.0"`) in system instructions and enforce JSON output mode (`response_format={"type": "json_object"}` on Groq, `response_mime_type="application/json"` on Gemini), followed by strict Pydantic `model_validate_json` validation on the server.
- Every persisted `CandidateProfile` and `AIUsageLog` records the `provider`, `model`, `prompt_version`, and `schema_version` (with nullable `input_tokens`/`output_tokens` when unavailable).

## Privacy and candidate evidence grounding

- Resumes are treated as untrusted input wrapped in `<UNTRUSTED_RESUME_CONTENT>` delimiters; LLMs receive no tool, shell, or database access.
- `prepare_resume_for_ai` excludes the `contact_information` section and redacts email addresses (`[EMAIL_REDACTED]`) and phone numbers (`[PHONE_REDACTED]`) before external transmission, enforcing `ai_max_input_chars` (`32,000`).
- External AI generation requires explicit user action and consent (`consent_external_ai=true`) with clear UI disclosure; opening a resume never triggers an LLM call automatically.
- `validate_and_ground_profile` checks every extracted skill, education, experience, internship, project, and certification against the source resume text:
  - Claims with no matching verbatim `source_excerpt` and no entity match in the source text are removed and flagged with `unsupported_claim_removed`.
  - Claims matching the entity name without a verbatim excerpt are flagged with `unverified_evidence_excerpt` for user review.
- Candidate profiles distinguish `ai_extracted`, `user_corrected`, and `user_added` entries, preserve `original_ai_profile_data` separately from user-reviewed `profile_data`, and stage regenerated drafts in `pending_ai_profile_data` when a profile has already been reviewed or confirmed.
