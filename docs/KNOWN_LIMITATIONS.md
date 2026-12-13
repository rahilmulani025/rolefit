# RoleFit Known Limitations

1. **Gemini Latency on Complex Schemas:** `gemini-3.5-flash` evaluated Q1 (`80.0`) and Q4 (`90.0`) in M9 run `59201379-7877-4787-a522-a8892ad13e9e` (`partially_completed`, Primary Quality `85.0`, Coverage `60.0%`, Adjusted `51.0`), while Q5 (`behavioral`) and `CandidateProfileData` timed out at `60–90s` (`gemini-3.5-flash-lite` succeeded on `CandidateProfileData` in `2186 ms` but returned transient `ai_provider_unavailable` on `JobRequirementsData`).
2. **Groq LLM Quota:** `openai/gpt-oss-120b` remains rate-limited (`rate_limit_exceeded`); Groq Whisper (`whisper-large-v3-turbo`) works normally.
3. **Production Walkthrough Scope:** Production registration, confirmation, signed-in profile initialization, session persistence, logout, and recovery were exercised with one authorized synthetic account. The broader hosted two-account, storage, AI, and speech walkthrough is tracked separately.
4. **Hardware Microphone Walkthrough:** Live transcription was verified using a synthesized local WAV (`whisper-large-v3-turbo`); physical microphone capture awaits manual owner testing.
5. **Docker & Disposable Postgres:** Docker Desktop daemon was not running on the local Windows host, so `backend/Dockerfile` runtime and `test_postgres_integration.py` await execution in CI or with Docker Desktop started.
6. **Two-Account Brevo Email Walkthrough & DOCX Visual Layout:** Hosted RLS isolation across 19 tables passed, while the 2-account Brevo email confirmation walkthrough and Word/LibreOffice DOCX visual layout inspection remain pending.
7. **OCR:** Image-only/scanned PDFs return an actionable warning rather than running OCR.
