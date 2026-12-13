# RoleFit Security and Privacy Architecture

## Authentication & Authorization
- Supabase Auth issues JWTs verified server-side on every protected FastAPI route via `CurrentUser`.
- Client-supplied `user_id` values are never trusted; ownership is derived strictly from the verified JWT subject.

## Database Isolation (Forced RLS)
- Runtime queries execute as the restricted `rolefit_runtime` role (`NOINHERIT NOSUPERUSER NOBYPASSRLS`) with `SET LOCAL request.jwt.claim.sub`.
- All 19 user-owned tables enforce `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` (`(SELECT auth.uid()) = user_id`), verified in M11 with zero cross-account visibility.

## Private Storage & Document Security
- Uploaded resumes are stored in a private Supabase Storage bucket (`resumes`) under `user_id/resume_id/original_file` with signed short-lived downloads.
- PDF/DOCX parsing enforces 5 MB size limits and bounded extraction; extracted text is rendered as untrusted plain text.

## Data Lifecycle & AI Privacy
- External AI processing (candidate profile extraction, job analysis, optimization, interview generation, evaluation, and speech transcription) requires explicit user consent.
- Personal contact information is minimized/excluded from external LLM prompts where not required.
- Voice audio is validated via container magic bytes and bounded duration checks (`<= 10 MB`, `<= 180s`), processed in memory, and never persisted to disk, DB, or Storage.
- `Cache-Control: private, no-store` is applied to sensitive interview, evaluation, and speech responses.
- `SecurityHeadersMiddleware` sets `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy: camera=(), geolocation=()`.
