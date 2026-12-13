# Build status

**Milestone M11.4 · Cloud Deployment Preparation & Provider Cutover (Local & Provider Cutover Complete — Awaiting Owner GitHub/Render/Vercel Account Auth for Cloud Push)**  
**Branch: `feat/m11-cloud-deployment` · Verified locally on December 13, 2026**

## Current implementation

- **Active AI Configuration (`backend/.env`, `backend/.env.example`, `render.yaml`)**:
  - `AI_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash`, `AI_FALLBACK_PROVIDER=groq`, `AI_FALLBACK_ENABLED=false`, `AI_TIMEOUT_SECONDS=90`.
  - `STT_PROVIDER=groq`, `STT_ENABLED=true`, `GROQ_STT_MODEL=whisper-large-v3-turbo`.
  - Added bounded `ThinkingConfig(thinking_budget=256)` and `httpx` timeout mapping in `backend/app/ai/providers/gemini_provider.py`, and `EVAL_BATCH_SIZE=1` in `evaluation_service.py` so per-answer progress persists on retry.
- **M9 Live Evaluation (`59201379-7877-4787-a522-a8892ad13e9e` on session `e9be91a9-5a75-45fc-964a-717c8d343105`)**:
  - Retried via `retry_evaluation_run` on Gemini `gemini-3.5-flash`: **2 of 3** submitted primary answers evaluated (`partially_completed`):
    - **Q1 (`technical`):** `80.0` (`technical_accuracy: 75`, `completeness: 75`, `relevance: 100`, `clarity_and_structure: 75`, `practical_reasoning: 75`) with verbatim answer evidence.
    - **Q4 (`resume_based`):** `90.0` (`experience_grounding: 100`, `technical_depth: 75`, `relevance: 100`, `problem_solving: 75`, `clarity_and_structure: 100`) with verbatim answer evidence.
    - **Q5 (`behavioral`):** `failed` (`AI generation timed out. Please try again.`).
  - **Persisted Report (`4247a86e-1627-4ad5-aba3-9d7dd81ae573`):** `primary_answer_quality: 85.0`, `primary_answer_coverage: 60.0%`, `primary_coverage_adjusted_score: 51.0`.
- **Gemini Regression Smoke Tests**:
  - `gemini-3.5-flash`: Interview answer evaluation Q1 (`80.0`, `18265 ms`), Q4 (`90.0`), and synthetic smoke (`12733 ms`) passed; `CandidateProfileData` timed out at 60s.
  - `gemini-3.5-flash-lite`: `CandidateProfileData` passed in `2186 ms`; `JobRequirementsData` returned transient `ai_provider_unavailable`.
- **Audio & Deployment Readiness**:
  - Pure-Python duration parsers verified across all 5 advertised formats (`wav`, `ogg` Opus, `mp4`, `webm` EBML, `mp3`).
  - `render.yaml`, `backend/Dockerfile`, `frontend/.env.example`, and `.github/workflows/checks.yml` (with `postgres-integration` job) are ready.

## Genuine Blockers Requiring Owner Action (Before M11.4 Cloud Deployment Completes)

1. **GitHub / Render / Vercel Account Access:** `gh`, `vercel`, and `render` CLIs are not installed/authenticated on this host, and no `git remote` is configured. Owner must create/authenticate the private `rolefit` GitHub repo and connect Render + Vercel (or authenticate CLIs).
2. **Docker Desktop & Chrome Remote Debugging:** Docker Desktop daemon is stopped locally, and Chrome's `"Allow remote debugging?"` prompt timed out.
3. **Manual Physical Microphone & Two-Account Brevo Inbox:** Pending manual owner testing.
