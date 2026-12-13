# Build status

**Milestone M11.4 · Production registration and authentication verified.**

**Repository: `https://github.com/rahilmulani025/rolefit` (`main`) · Backend URL: `https://rolefit-api-lo8j.onrender.com`**

## Render Backend Status (`rolefit-api` / `srv-dcf6on0473hc739ktsfg`)

- **Latest Live Deploy:** `dep-dcf6vl67bikc73a3jg5g` (`c1a2eaf`, `fix: bundle public Supabase CA cert for Linux container verify-full TLS`, `54s`, port `10000`).
- **Database TLS & Readiness:** Bundled public Supabase Root CA (`backend/app/certs/supabase-ca.crt`) resolved Windows-to-Linux `sslrootcert` path incompatibility while preserving `sslmode=verify-full`. `GET /api/v1/ready` returns `200 OK` (`940.3–947.9 ms` warm; `2645.6 ms` initial).
- **Public Health & Auth Guard:** `GET /health` (`200`, `611.8 ms` warm), `GET /api/v1/health` (`200`), `GET /api/v1/info` (`200`, `environment: production`), `GET /api/v1/auth/me` (`401 unauthorized`).
- **CORS:** Temporary `CORS_ALLOWED_ORIGINS=["http://localhost:3000"]` verified (`Access-Control-Allow-Origin: http://localhost:3000`).
- **Logs:** Clean `info`-level logs; zero tracebacks, TLS errors, or exposed secrets.
- **GitHub Actions CI:** Run `49094678060` (`frontend`, `backend`, `postgres-integration`) passed.

## Production registration diagnosis and verification

- On December 13, 2026, local and remote `main` started at `bdabd8a`. Submitting valid details at the production signup form displayed `Authentication is not configured in this environment.` The deployed Vercel bundle contained `http://localhost:3000https://rolefit-mu.vercel.app` as `NEXT_PUBLIC_SITE_URL`. The signup form rejected this value while building its confirmation redirect, before calling Supabase Auth.
- Replaced the Vercel Production value with `https://rolefit-mu.vercel.app`, rebuilt `main`, and verified the live signup bundle uses that exact origin. The existing Supabase project and deployed publishable key returned HTTP 200 for Auth settings, with email signup enabled and auto-confirm off. Supabase URL Configuration showed the production Site URL and the exact confirmation and recovery routes for both production and localhost.
- The corrected frontend reached the inbox screen. Hosted Supabase created the authorized test user. Brevo recorded `Delivered` and `Clicked` for both the confirmation and recovery messages. Both hosted templates use the configured redirect followed by the token-hash fragment. The production client generates `/auth/confirm` and `/reset-password` on the approved Vercel origin.
- Hosted Supabase confirmed the account, and password login reached the dashboard. Profile initialization then failed because the deployed origin-only API base sent relative profile calls to `/profile` (HTTP 404), while Render serves `/api/v1/profile` (HTTP 401 for guests). The client now defaults origin-only API bases to `/api/v1/` and preserves existing versioned bases. Regression coverage checks both profile read and update paths.
- After `918f486` reached Vercel production, Render recorded HTTP 200 for authenticated profile reads, and hosted PostgreSQL contained the new account's profile with its expected synthetic name. The signed-in dashboard survived refresh. Sign-out restored the login redirect, duplicate registration returned the generic inbox message, and missing input returned field-level errors.
- The production recovery request recorded a send in Supabase. After the recovery email was used, the original test password was rejected and hosted Supabase recorded a fresh successful sign-in. This recovery evidence combines Brevo click events, the live login result for the original password, and hosted Auth state.
- Render liveness and readiness returned HTTP 200. Guest `/api/v1/auth/me` returned 401. CORS preflight returned HTTP 200 for the exact production frontend origin. The guest dashboard redirected to login with the original route as its `next` value.
- Frontend lint, TypeScript, production build, and all 19 tests passed. Backend Ruff lint and format passed. Local pytest reported 101 passed and one opt-in PostgreSQL test skipped. All three GitHub Actions jobs passed for `918f486`, including PostgreSQL integration (run `49102414983`).

## Remaining Before Final Release

Run the broader hosted storage, AI, speech, and two-account walkthrough separately.
