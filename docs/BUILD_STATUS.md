# Build status

**Milestone M7 · ATS-Friendly Resume Builder, PDF & DOCX Export (Complete)**  
**Branch: `feat/m7-resume-builder-export` · Verified locally on December 13, 2026**

## Current implementation

### Milestone 7 (ATS-Friendly Resume Builder & Document Export)
- **Database schema & migration (`0006_resume_exports`)**: `public.resume_designs` and `public.resume_exports` with forced RLS, narrow `rolefit_runtime` grants, `UPDATE` trigger, and optimistic-locking `revision`.
- **Template registry & document layout (`backend/app/services/documents/`)**:
  - Built-in versioned templates: `classic` (`RoleFit Classic` v1.0), `modern` (`RoleFit Modern` v1.0), and `graduate` (`RoleFit Graduate` v1.0).
  - Controlled formatting settings (A4/Letter, approved font families, readable font-size/margin bounds, accent color, spacing, section order, optional section hiding, page numbers).
  - Internal IDs, provenance, evidence references, and scoring metadata stripped from exported documents. See [RESUME_RENDERING.md](RESUME_RENDERING.md).
- **PDF & DOCX Renderers**:
  - `pdf_renderer.py` (`reportlab_v1`): Flowable ReportLab PDF generation with selectable text, `KeepTogether` orphan-heading protection, automatic pagination, markup escaping, and Base-14 WinAnsi font handling.
  - `docx_renderer.py` (`python_docx_v1`): Native Word paragraph/heading/bullet-list generation via `python-docx`.
- **Post-render Validation & Readability (`document_validator.py`, `readability_assessor.py`)**:
  - Validates `%PDF-` / `PK` signatures, PyMuPDF page bounds/text extraction, candidate name & heading preservation, technical punctuation (`C++`, `C#`, `.NET`, `Node.js`, `%`), and zero metadata leakage.
  - Reuses M5 `score_ats_readability` (`rolefit_score_v1`) on actual extracted text from the generated PDF/DOCX (`page_count = null` for DOCX).
- **Builder & Export APIs (`/api/v1`)**: `GET /resume-templates`, `GET /resume-versions/{id}/design`, `PUT /resume-versions/{id}/design`, `POST /resume-versions/{id}/clone-version`, `POST /resume-versions/{id}/preview`, `POST /resume-versions/{id}/exports`, `GET /resume-versions/{id}/exports` (with `PUT` and `expose_headers` enabled in CORS).
- **Frontend integration**: `frontend/src/services/resume-exports.ts`, upgraded `/builder` (`Open Builder` action), `/builder/[versionId]` (3 templates with layout thumbnails, formatting controls, content editor with immutable `Save as new version`, Fast Structured Preview + Actual PDF Preview, PDF & DOCX downloads, Readability Report + non-guarantee disclaimer, and responsive 390px mobile tabs).

### Prior milestones (M0–M6 preserved)
- M0–M6 foundation, Supabase Auth, `0001_profiles`–`0005_resume_optimization`, private Storage, PDF/DOCX extraction, AI candidate-profile generation/review, job analysis + deterministic RoleFit scoring, and evidence-linked optimization remain intact.

## Regression & verification results

| Check | Result |
| --- | --- |
| `uv run --no-sync pytest` (backend) | **84 passed, 1 skipped** (`test_postgres_integration.py` opt-in test skipped without `ROLEFIT_TEST_POSTGRES_URL`). |
| `uv run --no-sync ruff check .` & `ruff format --check .` | **Passed** (`All checks passed!`, 97 files formatted). |
| `npm run lint` (frontend) | **Passed** (`eslint .`). |
| `npm run typecheck` (frontend) | **Passed** (`next typegen && tsc --noEmit`). |
| `npm test` (frontend) | **9 passed** (`resumes.test.ts`, `analyses.test.ts`, `optimizations.test.ts`, `resume-exports.test.ts`). |
| `npm run build` (frontend) | **Passed** (compiled cleanly, including `/builder` and `/builder/[versionId]`). |
| Hosted Alembic & DB readiness | `alembic current` → `0006_resume_exports (head)`; `alembic check` → `No new upgrade operations detected.`. |
| Six template-format matrix | Verified `classic`, `modern`, `graduate` × `pdf`, `docx` (plus multi-page PDF A4 & Letter dimensions and PyMuPDF page-1 PNG renders). |
| Live E2E browser check (`http://localhost:3000`) | Verified `"M6 E2E Backend Draft"` → `/builder/[versionId]` → Classic PDF Preview → Modern US Letter + page numbers persisted across reload → Export PDF (`100/100`, 1 page, 2 KB) & Export DOCX (`100/100`, 36 KB) → Content edit saved as immutable `"M7 E2E Edited Draft"` (Version #2) → Graduate template preview → `390px` mobile zero overflow → focused M6 Reject/Undo check. Zero console errors and zero failed network requests. |

## Verification screenshots

Stored in `C:\Users\Rahil Mulani\.gemini\antigravity\brain\49bd27be-936c-4e57-a1ad-97a6703c5b44\verification_screenshots\m7_e2e\`:
- `01-builder-editor-1440.png`
- `02-builder-mobile-390.png`

## Deferred M2.1 acceptance checks (scheduled for M11)

- Formal two-account hosted E2E walkthrough with dedicated test recipients (Brevo email delivery, confirmation link, recovery link reuse/expiry, and two-account direct Data API RLS isolation check).

## Pending milestones

- **M8–M11**: AI interview engine, rubric evaluation, performance reports, voice/UX polish, and full E2E acceptance.
