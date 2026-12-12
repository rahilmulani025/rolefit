# Database schema

## Version-controlled schema

Alembic revision `0001_profiles` defines `public.profiles`. Its UUID primary key references `auth.users.id` with cascade deletion. The profile has an optional trimmed `full_name` of 2–100 characters, an optional constrained `career_stage`, and timezone-aware creation and update timestamps. A trigger sets `updated_at` on changes. Career stages are `student`, `fresh_graduate`, `early_career_professional`, `working_professional`, and `other`. Supabase Auth retains email and password information.

RLS restricts reads, inserts, and updates to the subject represented by `auth.uid()`. The Data API's authenticated role can read and update its own editable columns. RoleFit's restricted backend login also receives the minimal insert grant used for idempotent creation. SQLAlchemy passes the verified subject transaction-locally and uses that same ID in every query. Alembic tracks revision state in `public.alembic_version`.

## Planned entities

| Entity | Proposed role and relationships |
| --- | --- |
| Resume | Owned upload with original private storage reference, media type, checksum, and processing status. |
| Candidate profile version | Structured snapshot derived from a resume, including parser version, evidence references, and review state. One resume can have multiple snapshots. |
| Target job | Owned role and original job description with one or more versions of extracted requirements. |
| RoleFit analysis | Links one candidate snapshot and job requirement snapshot. Records rubric version, score breakdown, match evidence, and gap categories. |
| Resume suggestion | Links an analysis to proposed wording, original evidence, and a review decision or candidate edit. |
| Resume version | Stores approved resume content tied to its source resume and review decisions. |
| Export artifact | Associates a resume version with a format, template version, and private storage object. |
| Interview session | Links a user, target job, and optional candidate snapshot. Stores interview configuration and status. |
| Interview question and answer | Ordered questions within a session and user responses linked to those questions. |
| Evaluation and report | Records answer rubric results, versioned feedback, and a session-level summary. |
| AI usage log | Records sanitized provider usage and prompt versions for cost and service tracking. |

Plan for ownership checks at database and storage boundaries. Determine retention, account deletion, foreign-key behavior, and row-level policies during M2. Save source and version references so future edits preserve provenance.
