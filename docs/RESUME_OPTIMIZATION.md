# RoleFit Resume Optimization Architecture (Milestone 6)

## Overview

Milestone 6 introduces an evidence-linked, human-in-the-loop resume optimization workflow built on top of M3 resume extractions, M4 candidate profiles, and M5 job analysis snapshots.

## Core Principles

1. **Originality preservation**: The original uploaded PDF/DOCX file and its M3 extraction remain untouched.
2. **Immutable baseline**: Each optimization session constructs a canonical `ResumeDocumentData` (`schema_version = "1.0"`) from the M3 extraction + immutable M5 `candidate_profile_snapshot`, keeping local contact information out of external AI prompts.
3. **Targeted recommendations over blind rewrites**: The `resume_optimization_v1` prompt requests structured section/entry-level recommendations with `candidate_evidence_references` and `job_requirement_references`.
4. **Application-side factual validation**: `optimization_validator.py` checks target sections/entries, verifies requirement IDs and candidate evidence excerpts, blocks invented metrics/percentages/numbers/skills (`rejected_unsupported`), and flags unverified scale/leadership claims (`needs_clarification`).
5. **Advisory separation**: `skill_development` (`advisory_only`) and `clarification_required` (`request_clarification`) are strictly separated from document-mutating edits and cannot be applied directly to the draft.
6. **Deterministic transformation & optimistic locking**: `document_transformer.py` rebuilds `current_document` deterministically from `baseline_document` + accepted/edited recommendations, bumping `revision` on each mutation and rejecting stale `expected_revision` requests with HTTP `409`.
7. **Comparable before-vs-after scoring**: `compare_optimization_scores` runs M5 `run_hybrid_matching(..., use_ai_semantic=False)` and `compute_rolefit_score` using identical effective weights and preserving the baseline `ats_readability` score (`ats_is_provisional = true`) until M7 document export.
8. **Immutable saved versions**: `save_resume_version` persists a numbered `ResumeVersion` snapshot (`document_data`, `score_snapshot`, `accepted_recommendation_ids`) for M7 PDF/DOCX rendering.
