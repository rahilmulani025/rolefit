# Build status

**Milestone M10 · Voice Interviews, Adaptive Intelligence & Final UX Enhancements (Implemented — live Groq Whisper STT smoke & honest UI verified; live Groq LLM evaluation/adaptation pending quota refresh)**  
**Branch: `feat/m10-voice-adaptive-interviews` · Verified locally on December 13, 2026**

## Current implementation

### Milestone 10 (Voice Interviews, Adaptive Intelligence & UX Enhancements)
- **Database schema & migration (`0009_voice_adaptive_interviews`)**: Added `input_mode` and `input_metadata` to `public.interview_answers`, and created `public.interview_adaptive_decisions` with forced RLS, `rolefit_runtime` grants, and `uq_adaptive_decisions_session_trigger`.
- **Speech-to-Text (`backend/app/services/speech/`, `backend/app/api/v1/speech.py`)**:
  - `GET /api/v1/speech/capabilities` and `POST /api/v1/interview-sessions/{session_id}/questions/{question_id}/transcribe` (`Cache-Control: private, no-store`).
  - Magic-byte container validation (`webm`, `ogg`, `wav`, `mp4`, `mp3`), `10 MB` size limit, `180s` max duration (with WAV header duration parsing), explicit `consent_external_audio`, in-memory Groq `whisper-large-v3-turbo` transcription with technical vocabulary hints, and redacted `AIUsageLog` entries (no raw audio persisted).
- **Adaptive Difficulty (`backend/app/services/interview/adaptive_engine.py`)**:
  - `adaptive_difficulty_v1`: deterministic policy (`< 40` decrease, `40–79.9` maintain, `>= 80` increase) using at least 2 recent primary formative assessments (reusing M9 rubrics + `compute_answer_weighted_score`), 2-answer cooldown, difficulty clamping, single future primary question replacement preserving category allocation, and graceful degradation on provider rate-limit/failure. See [ADAPTIVE_INTERVIEW_POLICY.md](ADAPTIVE_INTERVIEW_POLICY.md).
- **Evaluation Statistics Fix & M9 Retry Bugfix**:
  - Fixed `UnboundLocalError` in `upsert_performance_report` (`return existing`) in `backend/app/repositories/evaluations.py`.
  - Updated `get_performance_overview`, `/performance`, and `/dashboard` so failed evaluation runs (`status='failed'`, `evaluated_answer_count=0`) no longer count toward `evaluated_interviews_count` or show a baseline notice, while reporting `completed_interviews_count`, `failed_evaluations_count`, and `awaiting_evaluation_count` accurately.
- **Frontend Voice, TTS, Resume-Only & UX**:
  - `frontend/src/services/speech.ts`, `voice-recorder.tsx` (real `getUserMedia`/`MediaRecorder`, `isTypeSupported`, amplitude bar, track/URL cleanup, editable transcript review, confirm-before-replace draft), `question-speaker.tsx` (`SpeechSynthesis` playback, speed, voice selector, auto-cancel). See [VOICE_INTERVIEWS.md](VOICE_INTERVIEWS.md).
  - Upgraded `/interviews/[sessionId]` (text/voice switcher, provenance metadata, adaptive level display), `/interviews/new` (3-mode context: `job_analysis`, `resume_profile`, `role_only`, `?profileId=`, `?topic=` -> `focus_topic`, voice/TTS preferences, adaptive consent), `candidate-profile-card.tsx` (`Start Mock Interview`), and `app-shell.tsx` mobile header (`390px` overflow fix).

### Prior milestones (M0–M9 preserved)
- M0–M9 foundation, Supabase Auth, `0001_profiles`–`0008_interview_evaluations`, private Storage, PDF/DOCX extraction, AI candidate-profile generation/review, job analysis + deterministic scoring, optimization, ATS PDF/DOCX builder/export, AI mock interviews, and interview evaluation infrastructure remain intact.

## Regression & verification results

| Check | Result |
| --- | --- |
| `uv run --no-sync pytest` (backend) | **99 passed, 1 skipped** (`test_postgres_integration.py` opt-in test skipped without `ROLEFIT_TEST_POSTGRES_URL`). |
| `uv run --no-sync ruff check .` & `ruff format --check .` | **Passed** (`All checks passed!`, 138 files formatted). |
| `npm run lint` (frontend) | **Passed** (`eslint .`, 0 errors, 0 warnings). |
| `npm run typecheck` (frontend) | **Passed** (`next typegen && tsc --noEmit`). |
| `npm test` (frontend) | **17 passed** (`resumes`, `analyses`, `optimizations`, `resume-exports`, `interviews`, `evaluations`, `speech`). |
| `npm run build` (frontend) | **Passed** (production build). |
| Hosted Alembic & DB readiness | `alembic current` → `0009_voice_adaptive_interviews (head)`; `alembic check` → `No new upgrade operations detected.`. |
| Live Groq Whisper STT smoke test | **Passed** (`groq` / `whisper-large-v3-turbo`, `2875ms`, `8.62s` local WAV, preserved `REST API`, `Python`, `FastAPI`, `PostgreSQL`, `SQLAlchemy`, `Docker`). |
| Live Groq LLM M9 retry (`59201379-7877-4787-a522-a8892ad13e9e`) | Fixed `upsert_performance_report` bug; Groq LLM (`openai/gpt-oss-120b`) remained rate-limited (`failed: 3`, `evaluated: 0`). |
| Live E2E browser check (`http://localhost:3000`) | Verified `/performance` (`0` evaluated, `1 awaiting · 1 failed`, warning banner), `/dashboard` (`1 completed · 1 failed evaluation`), `/interviews/new?topic=PostgreSQL` (`Job Analysis`, `Resume Profile`, `Role-Only`, targeted topic, voice/TTS prefs, adaptive consent), and fixed `390px` mobile header overflow in `app-shell.tsx`. Zero console/network errors. |

## Verification screenshots

Stored in `C:\Users\Rahil Mulani\.gemini\antigravity\brain\49bd27be-936c-4e57-a1ad-97a6703c5b44\verification_screenshots\m10_e2e\`:
- `01-performance-honest-stats-1440.png`
- `02-dashboard-honest-stats-1440.png`
- `03-interview-new-voice-adaptive-1440.png`
- `04-interview-new-mobile-390.png`

## Deferred M2.1 & remaining M11 acceptance checks

- Formal two-account hosted E2E walkthrough (Brevo email delivery, confirmation/recovery links, two-account RLS isolation).
- Live Groq LLM M9 retry (`59201379-7877-4787-a522-a8892ad13e9e`), live adaptive question replacement, and real hardware microphone browser walkthrough once Groq LLM quota refreshes.
