# Build status

**Milestone M4 · AI Infrastructure and Candidate Intelligence (Complete)**  
**Branch: `feat/m4-ai-candidate-intelligence` · Verified locally on December 12, 2026**

## Current implementation

### Milestone 4 (AI Infrastructure & Candidate Intelligence)
- **AI provider abstraction (`backend/app/ai/`)**:
  - `providers/base.py`, `providers/factory.py`, `providers/groq_provider.py` (`groq==1.7.0`, default `openai/gpt-oss-120b`), `providers/gemini_provider.py` (`google-genai==3.9.0`, default `gemini-3.5-flash`), `service.py` (bounded retries, operation deadline, opt-in fallback disabled by default), `exceptions.py`.
  - Versioned prompt template `candidate_profile_extraction_v1` with `<UNTRUSTED_RESUME_CONTENT>` delimiters; privacy-aware `prepare_resume_for_ai` excluding `contact_information` and scrubbing emails/phones.
  - Deterministic `validate_and_ground_profile` verifying claims and verbatim excerpts against source resume text, removing ungrounded claims (`unsupported_claim_removed`) and flagging missing excerpts (`unverified_evidence_excerpt`).
- **Database schema & migration (`0003_candidate_profiles`)**:
  - `public.candidate_profiles` (`profile_data`, immutable `original_ai_profile_data`, `pending_ai_profile_data` for safe regeneration, `review_status`, `generation_status`, `provider`, `model`, `prompt_version`, `source_checksum`, `confirmed_at`) and `public.ai_usage_logs` (redacted token/latency/error metadata only).
  - Forced RLS (`(SELECT auth.uid()) = user_id`), narrow `rolefit_runtime` grants, and cascade delete on resume removal.
- **Candidate profile APIs**:
  - `GET /api/v1/ai/capabilities`, `POST /api/v1/resumes/{resume_id}/candidate-profile/generate`, `GET /api/v1/resumes/{resume_id}/candidate-profile`, `GET /api/v1/candidate-profiles/{profile_id}`, `PATCH /api/v1/candidate-profiles/{profile_id}`, `POST /api/v1/candidate-profiles/{profile_id}/confirm`, `POST /api/v1/candidate-profiles/{profile_id}/regenerate`, `POST /api/v1/candidate-profiles/{profile_id}/accept-regeneration`.
- **Frontend integration**:
  - `frontend/src/services/candidate-profiles.ts` (independent 90s AI generation timeout), `CandidateProfileCard` on `/resumes/[resumeId]` (explicit external-AI disclosure & consent, no auto-LLM calls on page load), dedicated `/resumes/[resumeId]/profile` review/edit/confirm workspace, and `/analysis/new` candidate-profile status integration.

### Prior milestones (M0–M3 preserved)
- M0–M3 foundation, Supabase Auth, `0001_profiles`, `0002_resumes`, private Storage, PDF/DOCX extraction, and resume management remain intact.

## Regression & verification results

| Check | Result |
| --- | --- |
| `uv run --no-sync pytest` (backend) | **65 passed, 1 skipped** (`test_postgres_integration.py` opt-in test skipped without `ROLEFIT_TEST_POSTGRES_URL`). |
| `uv run --no-sync ruff check .` & `ruff format --check .` | **Passed** (`All checks passed!`, `58 files already formatted`). |
| `npm run lint` (frontend) | **Passed** (`eslint .`). |
| `npm run typecheck` (frontend) | **Passed** (`next typegen && tsc --noEmit`). |
| `npm test` (frontend) | **3 passed** (`src/services/resumes.test.ts`). |
| `npm run build` (frontend) | **Passed** (compiled cleanly, including `/resumes/[resumeId]/profile`). |
| Hosted Alembic & DB readiness | `alembic current` → `0003_candidate_profiles (head)`; `alembic check` → `No new upgrade operations detected.`; `/api/v1/ready` → `200 {"status": "ok"}`. |
| Live provider smoke tests (synthetic resume) | **Groq (`openai/gpt-oss-120b`)**: passed (`2734 ms`, `2738`/`778` tokens, grounded skills & experience). **Gemini (`gemini-3.5-flash`)**: passed (`35577 ms`, `2711`/`569` tokens, grounded skills; note `gemini-2.5-flash` returned 404 for new users on the configured account, and `response_schema` grammar compilation rejected large array bounds so JSON-object mode + server Pydantic validation is used). |
| Live E2E browser check (`http://localhost:3000`) | Verified live **DOCX** upload (`synthetic_resume.docx`) & `python-docx` extraction, no auto-LLM call on `/resumes/[resumeId]`, external AI disclosure & consent, live Groq `openai/gpt-oss-120b` generation, `/resumes/[resumeId]/profile` evidence inspection, editing (`User corrected` / `User added`), saving, confirming (`Confirmed`), PostgreSQL persistence across reload, `/analysis/new` Step 4 `Confirmed` status, `390px` mobile zero-overflow layout, and cascade deletion. Zero console errors. |

## Verification screenshots

Stored in `C:\Users\Rahil Mulani\.gemini\antigravity\brain\49bd27be-936c-4e57-a1ad-97a6703c5b44\verification_screenshots\m4_e2e\`:
- `01-resume-detail-ai-card-1440.png`
- `02-profile-review-confirmed-1440.png`
- `03-analysis-new-profile-status-1440.png`
- `04-profile-review-mobile-390.png`

## Deferred M2.1 acceptance checks (scheduled for M11)

- Formal two-account hosted E2E walkthrough with dedicated test recipients (Brevo email delivery, confirmation link, recovery link reuse/expiry, and two-account direct Data API RLS isolation check).

## Pending milestones

- **M5**: Job description parsing and deterministic RoleFit scoring.
- **M6–M11**: Resume optimization, ATS export, mock interviews, performance reporting, and full E2E acceptance.
