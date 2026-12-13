# RoleFit Testing Report (Milestone 11)

## Automated Suites
- **Backend (`uv run --no-sync pytest`):** `101 passed, 1 skipped` (`test_postgres_integration.py` skipped without `ROLEFIT_TEST_POSTGRES_URL` because Docker Desktop daemon is not running locally).
- **Backend Lint & Format (`ruff check .`, `ruff format --check .`):** Passed (`All checks passed!`).
- **Frontend (`npm run lint`, `npm run typecheck`, `npm test`, `npm run build`):** All passed (`17 passed` across 6 test suites, `eslint .` 0 errors/0 warnings, `tsc --noEmit` 0 errors).

## Live & Hosted Verification
- **Hosted DB Migrations:** `0009_voice_adaptive_interviews (head)`, `alembic check` clean.
- **Hosted RLS Isolation:** Verified across all 19 tables under `rolefit_runtime` (`0` rows visible to second account).
- **Live Groq Whisper STT (`whisper-large-v3-turbo`):** Passed (`2875 ms` for `8.62s` local WAV; preserved `REST API`, `Python`, `FastAPI`, `PostgreSQL`, `SQLAlchemy`, `Docker`).
- **Resume Export Render Benchmark (`classic`, `modern`, `graduate` × `a4`, `letter`):** PDF `9.2–17.5 ms` (`2.5 KB`), DOCX `63.5–68.5 ms` (`37.2 KB`).
- **Live Browser Verification:** Verified `/performance`, `/dashboard`, and `/interviews/new?topic=PostgreSQL` at `1440x900` with zero console/network errors; fixed `390x844` mobile header overflow in `app-shell.tsx`.
- **Pending Live Items:** Groq LLM (`openai/gpt-oss-120b`) returned `rate_limit_exceeded` during M9 retry (`59201379-7877-4787-a522-a8892ad13e9e`), so live M9 scoring, live adaptive replacement, and physical hardware mic walkthrough remain pending.
