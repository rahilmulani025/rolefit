# RoleFit Deployment Guide

## Deployed Backend Service (Render)
- **Service:** `rolefit-api` (`srv-dcf6on0473hc739ktsfg`, Blueprint `exs-dcf6nu8473hc739krmdg`)
- **Backend URL:** `https://rolefit-api-lo8j.onrender.com`
- **Database TLS:** Uses restricted `rolefit_runtime` `DATABASE_URL` with `sslmode=verify-full` and bundled public Supabase Root CA (`backend/app/certs/supabase-ca.crt`) for Linux container portability.

## Recommended Architecture (Pending Owner Approval)
- **Frontend:** Vercel (Next.js App Router, `frontend/`)
- **Backend:** Render or Railway (Dockerized FastAPI, `backend/Dockerfile`)
- **Database, Auth & Storage:** Existing Supabase project (PostgreSQL + Auth + private `resumes` bucket)
- **Email:** Existing Brevo SMTP
- **AI & Speech:** Existing Groq (`openai/gpt-oss-120b`, `whisper-large-v3-turbo`) and Gemini (`gemini-3.5-flash`)

## Backend Environment Variables
Configure in Render/Railway (never commit secrets):
- `APP_ENV=production`, `LOG_LEVEL=INFO`
- `CORS_ALLOWED_ORIGINS=["https://<your-vercel-domain>"]`
- `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`
- `DATABASE_URL` (restricted `rolefit_runtime` role with `sslmode=require`)
- `AI_PROVIDER=groq`, `AI_FALLBACK_PROVIDER=gemini`, `AI_FALLBACK_ENABLED=false`
- `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash`
- `AI_TIMEOUT_SECONDS=60`, `AI_MAX_RETRIES=2`
- `STT_PROVIDER=groq`, `STT_ENABLED=true`, `GROQ_STT_MODEL=whisper-large-v3-turbo`
- `STT_TIMEOUT_SECONDS=45`, `STT_MAX_AUDIO_MB=10`, `STT_MAX_DURATION_SECONDS=180`

## Frontend Environment Variables
Configure in Vercel:
- `NEXT_PUBLIC_SUPABASE_URL` uses the existing Supabase project origin.
- `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` uses that same project's publishable key.
- `NEXT_PUBLIC_API_BASE_URL=https://rolefit-api-lo8j.onrender.com` uses the backend origin. The client resolves relative API paths under `/api/v1/` and also accepts an existing versioned base URL.
- `NEXT_PUBLIC_SITE_URL=https://rolefit-mu.vercel.app` uses the exact public frontend origin. Replace any earlier localhost value in the Production scope and redeploy. Next.js inlines these public values at build time. A concatenated localhost and production URL prevents signup and recovery from constructing email redirects.

In Supabase Auth URL Configuration, set the Site URL to the production origin. Keep the exact production `/auth/confirm` and `/reset-password` URLs and the matching `http://localhost:3000` development URLs allowlisted. Keep email confirmation enabled. The existing Brevo templates use `{{ .RedirectTo }}#token_hash={{ .TokenHash }}` so the application can redeem the token when the user submits the form.

## Controlled Database Migration Strategy
1. Never run Alembic automatically from web worker replicas on startup.
2. Take a Supabase point-in-time/manual backup before applying migrations.
3. Run `uv run --no-sync alembic upgrade head` using `MIGRATION_DATABASE_URL` from a one-off admin/CI job.
4. Verify `alembic current` and `alembic check` (`No new upgrade operations detected.`).
5. Deploy backend container (`GET /health` returns HTTP 200).
6. Do not blindly run `alembic downgrade` on production data without verifying schema/data impact.

## Operational Troubleshooting
- **Auth failure:** Check `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and Supabase Auth redirect URLs.
- **DB connection failure:** Verify `DATABASE_URL` uses `rolefit_runtime`, `postgresql+psycopg://`, and TLS (`sslmode=require`).
- **Provider rate limits:** Check `ai_usage_logs.error_category` (`rate_limit_exceeded`); retry failed evaluation runs via `/retry`.
- **Audio transcription failure:** Verify `STT_ENABLED=true`, `GROQ_API_KEY`, and container format (`webm`, `ogg`, `wav`, `mp4`, `mp3` <= 10 MB, <= 180s).
