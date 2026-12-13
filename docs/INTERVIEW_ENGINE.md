# RoleFit Personalized AI Mock Interview Engine (Milestone 8)

## Overview

Milestone 8 implements personalized text-based mock interviews grounded in an owned completed job analysis, a confirmed candidate profile, or a role-only practice context. Final answer scoring and rubric evaluation are intentionally deferred to Milestone 9.

## Architecture

Backend modules live in `backend/app/services/interview/`:
- `planner.py`: Deterministic `build_interview_plan` allocating primary question categories (`technical`, `project_based`/`resume_based`, `behavioral`, `role_specific`, `gap_clarification`) to sum exactly to `primary_question_count` (`5`, `10`, `15`, or `20`), adapting when project/resume context is absent.
- `context_builder.py`: Builds an immutable, privacy-minimized `context_snapshot` (excluding contact PII) and SHA-256 `source_fingerprint`.
- `question_generator.py` & `interview_question_generation_v1.py`: Generates structured `InterviewQuestionBatch` via `AIService` outside open DB transactions, with bounded validation retry.
- `question_validator.py`: Verifies exact question count, deduplicates near-identical questions (`SequenceMatcher >= 0.86`), and flags unverified skill experience claims.
- `followup_generator.py` & `interview_followup_generation_v1.py`: Generates up to 1 follow-up per primary question and up to 3 per session grounded in the submitted answer.
- `session_service.py` & `answer_service.py`: Enforces state transitions (`ready -> in_progress -> paused -> in_progress -> completed`), optimistic-locking `revision` on drafts/answers, active duration tracking (excluding paused time), and public response filtering (`expected_concepts` and `evaluation_criteria` are never sent to the interview UI).

## M9 Evaluation Integration Contract

`session_service.get_evaluation_input_bundle(session, user_id=..., session_id=...)` returns the complete internal bundle for M9:
- `session_id`, `status`, `context_type`, `target_role`, `company`
- `context_snapshot` (immutable candidate profile, job requirements, and gap summary)
- Ordered `items[]` with `question_id`, `sequence_number`, `question_text`, `category`, `difficulty`, `topic`, `is_followup`, `parent_question_id`, `source_references`, `expected_concepts`, `evaluation_criteria`, `answer_text`, and `answer_status`.
