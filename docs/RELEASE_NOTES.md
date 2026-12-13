# RoleFit Release Notes (v1.0.0-rc1 — M11 Production Readiness)

- **End-to-End Platform:** Completed M0–M11 across Next.js App Router, FastAPI, Supabase Auth/Storage, and PostgreSQL (`0001_profiles` through `0009_voice_adaptive_interviews`).
- **Voice & Adaptive Interviews:** Added browser `MediaRecorder` + Groq `whisper-large-v3-turbo` transcription, `SpeechSynthesis` question playback, `resume_profile` & targeted topic setup, and `adaptive_difficulty_v1`.
- **Security & Operations:** Added `X-Request-ID` & defensive security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`), Ogg Opus/MP4/WAV duration validation, `backend/Dockerfile`, CI test coverage, and full acceptance/deployment documentation.
- **Release Gate:** Conditionally ready for M11.4 deployment pending owner approval, Docker image verification, and live Groq LLM quota refresh for final M9/adaptive smoke confirmation.
