# Build status

**Milestone M3 · Resume processing engine (Full-Stack Complete)**  
**Branch: `feat/m3-resume-processing` · Verified locally on December 12, 2026**

## Current implementation

### Milestone 3 Backend & Parser
- **Database schema & migration (`0002_resumes`)**: `public.resumes` and `public.resume_extractions` with UUID PKs, `ON DELETE CASCADE` FKs, `(user_id, checksum)` uniqueness, size/status constraints, `UPDATE` triggers, `ENABLE` + `FORCE ROW LEVEL SECURITY`, narrow `rolefit_runtime` grants, and `storage.objects` `INSERT`/`DELETE` owner policies on the private `resumes` bucket.
- **PDF & DOCX parsers**: PyMuPDF `1.25.5` (header validation, 30-page cap, reading-order block extraction, empty-page & password-protected PDF detection, `image_only_pdf` warning) and `python-docx 1.2.0` (zip-expansion guard, document-order paragraphs/headings/lists/tables).
- **Normalization & sectioning**: NFKC normalization preserving `C++`, `C#`, `.NET`, `Node.js`, emails, URLs, dates, percentages, and versions; deterministic 15-section grouping + `unclassified` fallback.
- **Private Storage & APIs (`/api/v1/resumes`)**: `POST`, `GET` (paginated), `GET /{id}`, `GET /{id}/extraction`, `GET /{id}/download` (`120s` signed URL), `PATCH /{id}`, `DELETE /{id}` authorized via user bearer token + Storage RLS with compensating delete on DB failure.

### Milestone 3 Frontend Integration
- **Typed API client & resume service**: Extended `frontend/src/lib/api-client.ts` (method/FormData support, structured `ApiError` codes, 15s JSON / 30s upload timeouts) and created `frontend/src/services/resumes.ts` with runtime decoders and error mapping.
- **My Resumes workspace (`/resumes`)**: `ResumeUploadPanel` (drag-and-drop, native picker, optional display name, indeterminate processing state, `AbortController` cancel), `ResumeList` with `ResumeStatusBadge` and action menu, pagination, empty/loading/error states, `RenameResumeDialog`, and `DeleteResumeDialog`.
- **Resume details & extraction review (`/resumes/[resumeId]`)**: Document metadata, short-lived signed URL download and inline PDF preview, collapsible detected sections with page/paragraph source refs, `Normalized text` / `Raw text` untrusted plain-text preview, and actionable parser warnings (including scanned/image-only PDF guidance).
- **Job Analysis wizard (`/analysis/new`) & Dashboard (`/dashboard`)**: `/analysis/new` Step 1 loads persisted resumes, supports inline upload, validates usability via backend before advancing, and preserves selection across Steps 1–4 (analysis submission remains pending M4–M5). `/dashboard` displays real saved resume counts and recent resumes.

## Regression & verification results

| Check | Result |
| --- | --- |
| `uv run --no-sync pytest` (backend) | **58 passed, 1 skipped** (`test_postgres_integration.py` opt-in test skipped without `ROLEFIT_TEST_POSTGRES_URL`). |
| `uv run --no-sync ruff check .` & `ruff format --check .` | **Passed** (`All checks passed!`, `41 files already formatted`). |
| `npm run lint` (frontend) | **Passed** (`eslint .`). |
| `npm run typecheck` (frontend) | **Passed** (`next typegen && tsc --noEmit`). |
| `npm test` (frontend) | **3 passed** (`src/services/resumes.test.ts` with mocked `fetch`). |
| `npm run build` (frontend) | **Passed** (Next.js production build compiled cleanly, including `/resumes/[resumeId]`). |
| Hosted Alembic & DB readiness | `alembic current` → `0002_resumes (head)`; `alembic check` → `No new upgrade operations detected.`; `/api/v1/ready` → `200 {"status": "ok"}`. |
| Live hosted E2E browser check (`http://localhost:3000`) | Verified authenticated `/resumes` upload, private Storage + PostgreSQL persistence, `/resumes/[resumeId]` section/text extraction review (`Normalized`/`Raw` toggle), persistence across reload, signed URL download & inline PDF preview, `Rename` dialog, `/analysis/new?resumeId=...` pre-selection & Steps 1–4 preservation, `/dashboard` real resume count (`2 saved`) & recent list, responsive layouts (`1440px`, `1024px`, `768px`, `390px` with zero horizontal overflow), and permanent `Delete` confirmation. Zero console errors. Note: user uploaded two PDF resumes during the live browser session (DOCX extraction was verified via automated backend tests); an initial `8s` timeout on concurrent detail load was fixed by raising the default `apiRequest` timeout to `15s`. |

## Verification screenshots

Stored in `C:\Users\Rahil Mulani\.gemini\antigravity\brain\49bd27be-936c-4e57-a1ad-97a6703c5b44\verification_screenshots\m3_e2e\`:
- `01-resumes-list-1440.png`
- `02-resume-detail-extraction-1440.png`
- `03-analysis-new-step4-1440.png`
- `04-dashboard-1440.png`
- `05-resumes-mobile-390.png`

## Deferred M2.1 acceptance checks (scheduled for M11)

- Formal two-account hosted E2E walkthrough with dedicated test recipients (Brevo email delivery, confirmation link, recovery link reuse/expiry, and two-account direct Data API RLS isolation check).

## Pending milestones

- **M4–M5**: Server-side AI adapters (Groq/Gemini), structured candidate profile extraction, job-description parsing, and deterministic RoleFit scoring.
- **M6–M11**: Resume optimization, ATS export, mock interviews, performance reporting, and full E2E acceptance.
