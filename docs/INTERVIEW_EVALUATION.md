# RoleFit Interview Evaluation & Performance Scoring (Milestone 9)

## Overview

Milestone 9 evaluates completed mock interviews using category-specific rubrics (`interview_score_v1`), application-side evidence grounding, deterministic weighted scoring, and persisted performance reports.

## Evaluation Architecture

Backend modules live in `backend/app/services/interview/`:
- `evaluation_rubrics.py`: Six versioned rubrics (`technical_v1`, `behavioral_v1`, `project_based_v1`, `role_specific_v1`, `resume_based_v1`, `gap_clarification_v1`) with integer percentage weights summing to `100` and explicit scoring anchors (`0`, `25`, `50`, `75`, `100`).
- `interview_answer_evaluation_v1.py`: Versioned prompt evaluating only submitted answers against the supplied rubric, distinguishing incorrect vs missing concepts, and treating answers as untrusted data.
- `evaluation_validator.py`: Verifies rubric criterion IDs and checks that all `evidence_references` and `evidence_excerpt` strings exist verbatim in the submitted answer (after whitespace/case normalization).
- `evaluation_scoring.py`: Deterministic Python scoring:
  - **Answer weighted score**: `sum(rating * effective_weight) / 100` (with inapplicable criteria normalized to 100%).
  - **Primary answer quality**: Mean weighted score of evaluated submitted primary answers (`null` if 0 evaluated).
  - **Primary answer coverage**: `100 * submitted_primary / total_primary`.
  - **Coverage-adjusted score**: `primary_answer_quality * (primary_answer_coverage / 100)`.
  - **Follow-up performance**: Separate mean weighted score of evaluated follow-up answers.
- `report_builder.py`: Deterministic aggregation of strengths, improvement areas, limitations, and prioritized preparation plan (prioritizing incorrect concepts, then repeated missing concepts, without inferring weaknesses from skipped questions).
- `evaluation_service.py`: Idempotent run creation via SHA-256 `source_fingerprint`, bounded batching (`EVAL_BATCH_SIZE = 4`), partial-failure preservation + `/retry`, and `/performance/overview` + `/performance/reports` analytics.

## Worked Numerical Scoring Example

Suppose a 5-question interview has 3 submitted primary answers (`Q1` technical = `82.5`, `Q4` resume_based = `75.0`, `Q5` behavioral = `80.0`), 1 skipped primary (`Q3`), 1 skipped primary (`Q6`), and 1 skipped follow-up (`Q2`):
- **Primary Answer Quality** = `(82.5 + 75.0 + 80.0) / 3 = 79.17%`
- **Primary Answer Coverage** = `3 / 5 = 60.0%`
- **Coverage-Adjusted Score** = `79.17 * 0.60 = 47.50%`
- **Follow-up Performance** = `null` (`Unavailable` — follow-up was skipped)
- **Overall Session Answer Coverage** = `3 / 6 = 50.0%`
