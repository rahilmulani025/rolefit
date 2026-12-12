# Build status

**Milestone M5 · Job Description Intelligence, Gap Analysis, and Deterministic RoleFit Scoring (Complete)**  
**Branch: `feat/m5-job-analysis-scoring` · Verified locally on December 12, 2026**

## Current implementation

### Milestone 5 (Job Analysis & Deterministic Scoring)
- **Database schema & migration (`0004_job_analysis`)**: `public.target_jobs`, `public.job_requirements`, and `public.analyses` (with immutable `candidate_profile_snapshot`, `source_fingerprint`, `component_scores`, `default_weights`, `effective_weights`, `overall_score`, `interpretation`, `assessment_coverage`, `match_results`, `gap_analysis`, `improvement_opportunities`) with forced RLS, narrow `rolefit_runtime` grants, and `UPDATE` triggers.
- **JD extraction & grounding**: `job_description_extraction_v1` prompt + `validate_and_ground_job_requirements` verifying excerpts against raw JD text, grouping alternatives, and clearing inferred numeric years when not explicitly stated.
- **Hybrid matching & deterministic scoring**:
  - `skill_normalizer.py` (`1.0`): conservative alias table preserving `Java != JavaScript`, `C != C++ != C#`, `SQL != NoSQL`, `React != React Native`.
  - `matching_engine.py` (`rolefit_match_v1`): exact/alias -> conservative fuzzy (`>= 0.90`) -> bounded AI semantic (`candidate_job_matching_v1`) -> Stage 4 evidence validation.
  - `scoring_engine.py` (`rolefit_score_v1`): Python-only deterministic scoring (`0.40S + 0.25E + 0.20K + 0.15A`), effective weight normalization for `not_assessable` components, non-overlapping employment duration (excluding projects), deduplicated keyword coverage, and M3 ATS readability checks. See [SCORING_METHODOLOGY.md](SCORING_METHODOLOGY.md).
- **Analysis APIs (`/api/v1/analyses`)**: `POST /api/v1/analyses`, `GET /api/v1/analyses` (paginated), `GET /api/v1/analyses/{analysis_id}`, `DELETE /api/v1/analyses/{analysis_id}`, `POST /api/v1/analyses/{analysis_id}/reanalyze`.
- **Frontend integration**: `frontend/src/services/analyses.ts`, upgraded `/analysis/new` (requiring a confirmed candidate profile + explicit consent), `/analysis/[analysisId]` (explainable score formula, component cards, expandable evidence, M6 placeholder), `/analysis` history, and `/dashboard` real analysis counts.

### Prior milestones (M0–M4 preserved)
- M0–M4 foundation, Supabase Auth, `0001_profiles`, `0002_resumes`, `0003_candidate_profiles`, private Storage, PDF/DOCX extraction, and AI candidate-profile generation/review remain intact.

## Regression & verification results

| Check | Result |
| --- | --- |
| `uv run --no-sync pytest` (backend) | **71 passed, 1 skipped** (`test_postgres_integration.py` opt-in test skipped without `ROLEFIT_TEST_POSTGRES_URL`). |
| `uv run --no-sync ruff check .` & `ruff format --check .` | **Passed** (`All checks passed!`, `72 files already formatted`). |
| `npm run lint` (frontend) | **Passed** (`eslint .`). |
| `npm run typecheck` (frontend) | **Passed** (`next typegen && tsc --noEmit`). |
| `npm test` (frontend) | **5 passed** (`resumes.test.ts` + `analyses.test.ts`). |
| `npm run build` (frontend) | **Passed** (compiled cleanly, including `/analysis`, `/analysis/[analysisId]`, `/analysis/new`). |
| Hosted Alembic & DB readiness | `alembic current` → `0004_job_analysis (head)`; `alembic check` → `No new upgrade operations detected.`; `/api/v1/ready` → `200 {"status": "ok"}`. |
| Live Groq M5 smoke test | `openai/gpt-oss-120b` extracted grounded requirements; `Postgres` alias matched; `Java` vs `JavaScript` distinction preserved; deterministic score `55.62` (`moderate_alignment`). |
| Live E2E browser check (`http://localhost:3000`) | Verified confirmed DOCX profile -> `/analysis/new` -> live Groq JD extraction & matching -> `/analysis/[analysisId]` (`47.3 / 100`, exact hand-calculated match: `0.50*33.33 + 0.3125*50.0 + 0.1875*80.0 = 47.29`, `Keywords` excluded as `Not assessable`, `Java` not matched to `JavaScript`, reload persistence) -> `/analysis` history -> `/dashboard` (`1 completed`) -> `390px` mobile zero overflow -> clean deletion. Zero console errors, zero failed network requests. |

## Verification screenshots

Stored in `C:\Users\Rahil Mulani\.gemini\antigravity\brain\49bd27be-936c-4e57-a1ad-97a6703c5b44\verification_screenshots\m5_e2e\`:
- `01-analysis-results-1440.png`
- `02-analysis-history-1440.png`
- `03-dashboard-analysis-1440.png`
- `04-analysis-results-mobile-390.png`

## Deferred M2.1 acceptance checks (scheduled for M11)

- Formal two-account hosted E2E walkthrough with dedicated test recipients (Brevo email delivery, confirmation link, recovery link reuse/expiry, and two-account direct Data API RLS isolation check).

## Pending milestones

- **M6–M7**: Evidence-linked resume optimization (`Optimize resume` workflow) and ATS PDF/DOCX export.
- **M8–M11**: AI interview engine, rubric evaluation, performance reports, voice/UX polish, and full E2E acceptance.
