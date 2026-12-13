# RoleFit Adaptive Interview Policy (`adaptive_difficulty_v1`)

## Overview
When an interview session is configured with `difficulty: "adaptive"` (and explicit adaptive consent), RoleFit adjusts future unattempted primary questions based on deterministic formative rubric scores of recently submitted primary answers.

## Difficulty Levels & Policy Thresholds
- **Supported levels:** `beginner`, `intermediate`, `advanced` (starting level: `intermediate`).
- **Minimum assessments:** At least `2` recent valid primary answer formative assessments (`MIN_ASSESSMENTS = 2`).
- **Thresholds (educational heuristics):**
  - Average `< 40.0`: decrease difficulty by 1 level (`score_below_40_decrease`).
  - Average `40.0` to `< 80.0`: maintain difficulty (`score_40_to_80_maintain`).
  - Average `>= 80.0`: increase difficulty by 1 level (`score_at_least_80_increase`).
- **Clamping & Cooldown:** Clamped at `beginner` and `advanced`; enforces a cooldown of `2` newly submitted primary answers after any applied difficulty change (`COOLDOWN_ANSWERS = 2`).
- **Non-triggering events:** Skipped questions, failed transcriptions, failed AI requests, answer length alone, typing speed, and voice characteristics never trigger difficulty changes.

## Question Replacement & Persistence
- **Formative assessment:** Reuses M9 category rubrics (`evaluate_answer_batch`) and deterministic Python `compute_answer_weighted_score`, cached privately in `interview_answers.input_metadata["formative_assessment"]`.
- **Single-question replacement:** Updates the next unattempted primary `InterviewQuestion` in-place while preserving `primary_question_count`, `category`, completed questions, and submitted answers.
- **Persistence:** Recorded in `public.interview_adaptive_decisions` (with `uq_adaptive_decisions_session_trigger` idempotency and forced RLS).
- **Graceful degradation:** If the AI provider is unavailable or rate-limited, the submitted answer is preserved, difficulty is maintained, and a non-blocking warning is added. Fixed-difficulty sessions are completely unaffected.
