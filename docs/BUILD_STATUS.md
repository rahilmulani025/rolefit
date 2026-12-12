# Build status

**Milestone M6 · Evidence-Linked AI Resume Optimization & Version Management (Complete)**  
**Branch: `feat/m6-resume-optimization` · Verified locally on December 12, 2026**

## Current implementation

### Milestone 6 (Evidence-Linked Resume Optimization & Version Management)
- **Database schema & migration (`0005_resume_optimization`)**: `public.optimization_sessions`, `public.optimization_recommendations`, and `public.resume_versions` with forced RLS, narrow `rolefit_runtime` grants, `UPDATE` triggers, and optimistic locking `revision`.
- **Canonical document schema & prompt (`resume_optimization_v1`)**: `ResumeDocumentData` (`schema_version = "1.0"`) preserving local contact information separately from sanitized AI inputs, plus targeted section/entry-level recommendation generation. See [RESUME_OPTIMIZATION.md](RESUME_OPTIMIZATION.md).
- **Factual validation & deterministic transformation**:
  - `optimization_validator.py`: verifies target sections/entries, grounded job requirement IDs, and verbatim candidate evidence excerpts; rejects invented metrics/percentages/numbers/technologies (`rejected_unsupported`) and flags unverified scale/leadership claims (`needs_clarification`); separates `advisory_only` and `request_clarification` from document-mutating edits.
  - `document_transformer.py`: deterministically rebuilds `current_document` from `baseline_document` + accepted/edited recommendations, preserving original uploaded files unchanged.
- **Comparable draft scoring**: `compare_optimization_scores` reuses M5 `run_hybrid_matching(..., use_ai_semantic=False)` and `compute_rolefit_score` with identical effective weights and provisional `ats_readability` (`ats_is_provisional = true`) until M7 export.
- **Optimization & Version APIs (`/api/v1`)**: `POST /analyses/{analysis_id}/optimizations`, `GET /optimizations`, `GET /optimizations/{id}`, `PATCH /optimizations/{id}/recommendations/{rec_id}`, `POST /optimizations/{id}/recommendations/{rec_id}/regenerate`, `GET /optimizations/{id}/draft`, `POST /optimizations/{id}/compare`, `POST /optimizations/{id}/save-version`, `GET /resume-versions`, `GET /resume-versions/{id}`, `DELETE /resume-versions/{id}`.
- **Frontend integration**: `frontend/src/services/optimizations.ts`, external AI disclosure & consent dialog on `/analysis/[analysisId]`, full optimization review workspace at `/optimization/[optimizationId]` (filters, original vs suggested comparison, evidence, validation warnings, accept/edit/reject/undo/regenerate, structured draft preview, comparable score card, save version dialog), upgraded `/builder` (saved versions, draft inspection modal, honest M7 export-pending state), removed `M6` sidebar badge in `app-shell.tsx`, and updated `/dashboard` saved-version summary.

### Prior milestones (M0–M5 preserved)
- M0–M5 foundation, Supabase Auth, `0001_profiles`–`0004_job_analysis`, private Storage, PDF/DOCX extraction, AI candidate-profile generation/review, and job analysis + deterministic RoleFit scoring remain intact.

## Regression & verification results

| Check | Result |
| --- | --- |
| `uv run --no-sync pytest` (backend) | **75 passed, 1 skipped** (`test_postgres_integration.py` opt-in test skipped without `ROLEFIT_TEST_POSTGRES_URL`). |
| `uv run --no-sync ruff check .` & `ruff format --check .` | **Passed** (`All checks passed!`, 83 files formatted). |
| `npm run lint` (frontend) | **Passed** (`eslint .`). |
| `npm run typecheck` (frontend) | **Passed** (`next typegen && tsc --noEmit`). |
| `npm test` (frontend) | **7 passed** (`resumes.test.ts`, `analyses.test.ts`, `optimizations.test.ts`). |
| `npm run build` (frontend) | **Passed** (compiled cleanly, including `/optimization/[optimizationId]` and `/builder`). |
| Hosted Alembic & DB readiness | `alembic current` → `0005_resume_optimization (head)`; `alembic check` → `No new upgrade operations detected.`. |
| Live Groq M6 smoke test | `openai/gpt-oss-120b` generated 2 valid `OptimizationGenerationBatch` recommendations (`2764` input / `802` output tokens). |
| Live E2E browser check (`http://localhost:3000`) | Verified `synthetic_resume.docx` -> confirmed AI profile -> `/analysis/new` (`57.4 / 100`) -> Optimize Resume disclosure/consent -> `/optimization/[id]` (7 recommendations, accepted summary rewrite -> `Revision 2`, Structured Draft Preview, Compare draft score `57.4%` / `+0.0`) -> Save version `"M6 E2E Backend Draft"` -> `/builder` persistence after reload, snapshot modal, disabled M7 export button -> `/dashboard` (`1 saved`, `1 completed`) -> `390px` mobile zero overflow. Zero console errors and zero failed network requests after final backend fix. |

## Verification screenshots

Stored in `C:\Users\Rahil Mulani\.gemini\antigravity\brain\49bd27be-936c-4e57-a1ad-97a6703c5b44\verification_screenshots\m6_e2e\`:
- `01-optimization-review-1440.png`
- `02-builder-versions-1440.png`
- `03-builder-mobile-390.png`
- `04-dashboard-m6-1440.png`

## Deferred M2.1 acceptance checks (scheduled for M11)

- Formal two-account hosted E2E walkthrough with dedicated test recipients (Brevo email delivery, confirmation link, recovery link reuse/expiry, and two-account direct Data API RLS isolation check).

## Pending milestones

- **M7**: Styled ATS-friendly PDF and DOCX document generation & download from saved `resume_versions`.
- **M8–M11**: AI interview engine, rubric evaluation, performance reports, voice/UX polish, and full E2E acceptance.
