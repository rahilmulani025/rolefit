# Database schema

## Version-controlled schema

### `0001_profiles` (`public.profiles`)
Alembic revision `0001_profiles` defines `public.profiles`. Its UUID primary key references `auth.users.id` with cascade deletion. The profile has an optional trimmed `full_name` of 2–100 characters, an optional constrained `career_stage`, and timezone-aware creation and update timestamps. A trigger sets `updated_at` on changes. Career stages are `student`, `fresh_graduate`, `early_career_professional`, `working_professional`, and `other`. Supabase Auth retains email and password information.

RLS restricts reads, inserts, and updates to the subject represented by `auth.uid()`. The Data API's authenticated role can read and update its own editable columns. RoleFit's restricted backend login also receives the minimal insert grant used for idempotent creation. SQLAlchemy passes the verified subject transaction-locally and uses that same ID in every query. Alembic tracks revision state in `public.alembic_version`.

### `0002_resumes` (`public.resumes` and `public.resume_extractions`)
Alembic revision `0002_resumes` adds resume persistence and extraction storage:

- **`public.resumes`**:
  - `id` (`UUID`, PK), `user_id` (`UUID`, FK `auth.users.id` `ON DELETE CASCADE`, indexed with `created_at`).
  - `original_filename` (`VARCHAR(255)`), `display_name` (`VARCHAR(150)`, trimmed, 1–150 chars).
  - `storage_path` (`VARCHAR(512)`, unique, `<user_id>/<resume_id>/original.<ext>`).
  - `content_type` (`VARCHAR(120)`), `file_size` (`INTEGER`, `1..5242880`), `checksum` (`VARCHAR(64)` SHA-256 hex, unique per `(user_id, checksum)` to prevent accidental duplicate uploads).
  - `processing_status` (`uploaded`, `processing`, `completed`, `completed_with_warnings`, `failed`), `processing_error` (`TEXT`, nullable).
  - `created_at`, `updated_at` (`TIMESTAMPTZ`, updated via trigger).
- **`public.resume_extractions`**:
  - `id` (`UUID`, PK), `resume_id` (`UUID`, unique FK `public.resumes.id` `ON DELETE CASCADE`), `user_id` (`UUID`, FK `auth.users.id` `ON DELETE CASCADE`, indexed).
  - `extraction_method` (`pymupdf` or `python_docx`), `parser_version` (`VARCHAR(64)`).
  - `raw_text` (`TEXT`), `normalized_text` (`TEXT`).
  - `detected_sections` (`JSONB` list of typed sections with page/paragraph/char-offset references and confidence).
  - `extraction_metadata` (`JSONB` page/paragraph/table/word/char counts and `is_image_only` flag).
  - `warnings` (`JSONB` list of structured parser/section warnings).
  - `created_at`, `updated_at` (`TIMESTAMPTZ`, updated via trigger).
- **RLS & grants**: Both tables have `ENABLE` + `FORCE ROW LEVEL SECURITY` scoped to `(SELECT auth.uid()) = user_id` for `SELECT`, `INSERT`, `UPDATE`, and `DELETE`, with narrow grants to `rolefit_runtime`.
- **Storage policies**: Adds `rolefit_resume_insert_own` and `rolefit_resume_delete_own` on `storage.objects` for `TO authenticated` scoped to `bucket_id = 'resumes'` and `(storage.foldername(name))[1] = (SELECT auth.uid()::text)`.

### `0003_candidate_profiles` (`public.candidate_profiles` and `public.ai_usage_logs`)
Alembic revision `0003_candidate_profiles` adds structured candidate-profile persistence and redacted AI usage tracking:

- **`public.candidate_profiles`**:
  - `id` (`UUID`, PK), `user_id` (`UUID`, FK `auth.users.id` `ON DELETE CASCADE`, indexed).
  - `resume_id` (`UUID`, unique FK `public.resumes.id` `ON DELETE CASCADE`).
  - `schema_version` (`VARCHAR(20)`), `profile_data` (`JSONB` active/reviewed profile), `original_ai_profile_data` (`JSONB` immutable AI snapshot), `pending_ai_profile_data` (`JSONB`, nullable staged regeneration draft).
  - `review_status` (`needs_review`, `corrected`, `confirmed`), `generation_status` (`completed`, `completed_with_warnings`, `failed`).
  - `provider` (`VARCHAR(32)`), `model` (`VARCHAR(100)`), `prompt_version` (`VARCHAR(64)`), `source_checksum` (`VARCHAR(64)`).
  - `created_at`, `updated_at` (`TIMESTAMPTZ`, updated via trigger), `confirmed_at` (`TIMESTAMPTZ`, nullable).
- **`public.ai_usage_logs`**:
  - `id` (`UUID`, PK), `user_id` (`UUID`, FK `auth.users.id` `ON DELETE CASCADE`, indexed with `created_at`).
  - `operation_type`, `provider`, `model`, `prompt_version`, `request_status` (`succeeded`, `failed`), nullable `input_tokens`/`output_tokens`, `latency_ms`, `retry_count`, nullable `error_category`, `created_at`.
  - Never stores API keys, prompts, raw AI responses, or resume text.
- **RLS & grants**: Both tables have `ENABLE` + `FORCE ROW LEVEL SECURITY` scoped to `(SELECT auth.uid()) = user_id` with least-privilege `rolefit_runtime` grants (`SELECT, INSERT, UPDATE, DELETE` on `candidate_profiles`; `SELECT, INSERT` on `ai_usage_logs`).

### `0004_job_analysis` (`public.target_jobs`, `public.job_requirements`, `public.analyses`)
Alembic revision `0004_job_analysis` adds target-job persistence, grounded job requirements, and immutable RoleFit analysis snapshots:

- **`public.target_jobs`**: `id`, `user_id` (FK `auth.users.id` cascade), `role_title` (2–200 chars), `company_name`, `location`, `job_description`, `description_checksum`, `created_at`, `updated_at`.
- **`public.job_requirements`**: `id`, `user_id`, `target_job_id` (FK cascade), `schema_version`, `requirements_data` (`JSONB`), `provider`, `model`, `prompt_version`, `source_checksum`, `warnings` (`JSONB`), `created_at`, `updated_at`.
- **`public.analyses`**: `id`, `user_id`, `resume_id` (FK cascade), `candidate_profile_id` (FK cascade), `target_job_id` (FK cascade), `job_requirements_id` (FK cascade), `candidate_profile_snapshot` (`JSONB`), `source_fingerprint`, `analysis_status`, `matching_version`, `scoring_version`, `component_scores` (`JSONB`), `default_weights` (`JSONB`), `effective_weights` (`JSONB`), `overall_score` (`FLOAT`, nullable), `interpretation`, `assessment_coverage` (`JSONB`), `match_results` (`JSONB`), `gap_analysis` (`JSONB`), `improvement_opportunities` (`JSONB`), `warnings` (`JSONB`), `created_at`, `updated_at`.
- **RLS & grants**: All three tables have `ENABLE` + `FORCE ROW LEVEL SECURITY` scoped to `(SELECT auth.uid()) = user_id`, `rolefit_runtime` `SELECT, INSERT, UPDATE, DELETE` grants, and `UPDATE` triggers.

## Planned entities

| Entity | Proposed role and relationships |
| --- | --- |
| Target job | Owned role and original job description with one or more versions of extracted requirements (M5). |
| RoleFit analysis | Links one candidate snapshot and job requirement snapshot. Records rubric version, score breakdown, match evidence, and gap categories (M5). |
| Resume suggestion | Links an analysis to proposed wording, original evidence, and a review decision or candidate edit (M6). |
| Resume version | Stores approved resume content tied to its source resume and review decisions (M6–M7). |
| Export artifact | Associates a resume version with a format, template version, and private storage object (M7). |
| Interview session | Links a user, target job, and optional candidate snapshot. Stores interview configuration and status (M8). |
| Interview question and answer | Ordered questions within a session and user responses linked to those questions (M8–M9). |
| Evaluation and report | Records answer rubric results, versioned feedback, and a session-level summary (M9). |
| AI usage log | Records sanitized provider usage and prompt versions for cost and service tracking (M4). |
