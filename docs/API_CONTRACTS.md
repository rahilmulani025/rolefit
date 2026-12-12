# API contracts

The local API is served at `http://localhost:8000`.

## Implemented in M0

| Method and path | Success response |
| --- | --- |
| `GET /health` | `200 {"status":"ok"}` |
| `GET /api/v1/health` | `200 {"status":"ok"}` |
| `GET /api/v1/info` | `200 {"name":"RoleFit","api_version":"v1","environment":"development"}` |

Health is a process liveness check. The metadata response reports the configured environment. Accepted values are `development`, `test`, `staging`, and `production`.

API errors use `{"error":{"code":"not_found","message":"Not Found"}}` for a missing path and the same shape for other application errors. Request validation failures return `422` with code `validation_error`. Unhandled errors return `500` with code `internal_server_error`. CORS preflights are handled by the transport middleware. Swagger UI, ReDoc, and OpenAPI JSON are available in development at `/docs`, `/redoc`, and `/openapi.json`.

## M2 account and readiness endpoints

| Method and path | Success response |
| --- | --- |
| `GET /api/v1/ready` | `200 {"status":"ok"}` when the profile schema is reachable. |
| `GET /api/v1/auth/me` | `200 {"id":"<uuid>","email":"<verified account email>"}`. |
| `GET /api/v1/profile` | Current user's profile. Creates it idempotently on first access. |
| `PATCH /api/v1/profile` | Updated current-user profile, returned after committing the transaction. |

The account routes require `Authorization: Bearer <Supabase access token>` and send private, non-cacheable responses. The profile shape contains `id`, nullable `full_name`, nullable `career_stage`, `created_at`, and `updated_at`. A PATCH accepts one or both of `full_name` and `career_stage`. A null career stage clears it. Identity, email, timestamps, empty updates, and unknown values are rejected with `422`.

Missing or invalid credentials return `401 unauthorized` with a Bearer challenge. Unverified email returns `403 email_unverified`. Missing or unavailable Auth or PostgreSQL configuration returns `503` with a stable error code and a generic message. Readiness checks PostgreSQL and the profile schema. Public liveness continues to report process health independently.

## Planned endpoints

The paths below are proposals for their respective milestones.

| Area | Candidate operations |
| --- | --- |
| Resumes | `POST /api/v1/resumes`, `GET /api/v1/resumes/{id}` |
| Targets and analysis | `POST /api/v1/jobs`, `POST /api/v1/analyses`, `GET /api/v1/analyses/{id}` |
| Optimization and exports | `POST /api/v1/analyses/{id}/suggestions`, `PATCH /api/v1/suggestions/{id}`, `POST /api/v1/resume-versions/{id}/exports` |
| Interview practice | `POST /api/v1/interviews`, `POST /api/v1/interviews/{id}/answers`, `GET /api/v1/interviews/{id}/report` |
