# Architecture

RoleFit uses a monorepo with independently runnable Next.js and FastAPI applications. Next.js handles presentation and browser interaction. Its typed API client reads the public API base URL and checks the health response at runtime. The browser makes the development health request directly, so FastAPI checks the browser origin through CORS.

## Backend modular monolith

One FastAPI process serves the API. Versioned routers expose HTTP contracts, Pydantic schemas validate boundaries, and core code owns settings, logging, and error formatting. As the application grows, services will handle use cases and scoring rules. Repositories will encapsulate database and storage access, models will represent persisted data, and AI adapters will wrap model providers. Routes will call services, which own orchestration and call repository or provider interfaces as needed.

Settings load from process variables and a local backend environment file. Development docs are available through Swagger UI and ReDoc. Explicit CORS origins allow browser health requests and token-bearing profile requests. CORS does not enable cookie credentials.

## Identity, profiles, and storage

Supabase Auth owns identities and password flows. The Next.js SSR adapter keeps sessions in cookies. Next.js Proxy verifies and refreshes the session on workspace requests, and the workspace layout also verifies the user with Supabase Auth. Confirmation and recovery email links use Supabase-issued one-time token hashes. Recovery verifies and updates a password in a server-side session that stays out of workspace cookies.

FastAPI validates every protected bearer token with the configured Supabase Auth `/user` endpoint. It then checks issuer, audience, expiry, role, and the UUID subject against the verified user. This supports the project's active signing algorithm and separates provider outage handling from invalid credentials. Public liveness stays independent of Supabase and PostgreSQL.

SQLAlchemy uses a bounded Psycopg connection pool. Each profile transaction sets the verified subject locally, and repository queries constrain reads and changes to that subject. A dedicated runtime login is subject to profile RLS and receives narrow grants. A separate operator connection applies Alembic revisions. Profiles are created idempotently on first authenticated profile access, so a pending email verification creates no application profile.

Storage uses a private `resumes` bucket configured in the Supabase dashboard. Migration `0001_profiles` supplies the owner-scoped read policy, and migration `0002_resumes` adds owner-scoped insert and delete policies on `storage.objects`. FastAPI authorizes Storage operations using the verified user's bearer token and generates short-lived signed URLs (`120s` TTL) for downloads. Original uploads are preserved under `<user_id>/<resume_id>/original.<ext>`, and `public.resumes` / `public.resume_extractions` persist metadata and deterministic extraction outputs. See [Supabase setup guide](SUPABASE_SETUP.md) and [API contracts](API_CONTRACTS.md).

## AI integration (M4)

Backend services call a provider-independent `AIService` (`backend/app/ai/`) with `GroqProvider` (`openai/gpt-oss-120b`) and `GeminiProvider` (`gemini-3.5-flash`) adapters. Provider-specific credentials, versioned prompts (`candidate_profile_extraction_v1`), bounded retries, timeouts, and opt-in fallback stay on the server. `prepare_resume_for_ai` excludes contact sections and scrubs emails/phones before transmission. `validate_and_ground_profile` validates structured Pydantic output and source evidence against the resume text before persisting `public.candidate_profiles` and redacted `public.ai_usage_logs` (without holding database transactions open during external AI calls). In M5, `analysis_service` extracts grounded job requirements (`job_description_extraction_v1`), runs the 4-stage hybrid matching engine (`rolefit_match_v1` with `candidate_job_matching_v1` for unresolved items), and delegates all scoring to deterministic Python (`scoring_engine.py`, `rolefit_score_v1`), persisting immutable analysis snapshots in `public.analyses`. See [AI strategy](AI_STRATEGY.md) and [Scoring methodology](SCORING_METHODOLOGY.md).

## Planned document processing

1. Validate file type, size, and ownership before accepting a resume. Store the original privately.
2. Extract text and document structure using PyMuPDF or python-docx. Record parse issues and source references.
3. Convert extracted material into typed candidate evidence and parse the job description into typed requirements.
4. Compare candidate evidence with requirements and compute a versioned score and gap report.
5. Produce reviewable suggestions linked to evidence. Store user approval separately from the original.
6. Generate versioned ATS-friendly exports from approved content with ReportLab and python-docx. Associate each artifact with its approved source version.
