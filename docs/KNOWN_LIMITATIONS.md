# RoleFit Known Limitations

1. **Groq LLM Quota:** `openai/gpt-oss-120b` returned `rate_limit_exceeded` during M9/M10/M11 live evaluation retries (`59201379-7877-4787-a522-a8892ad13e9e`); live M9 evaluation and live adaptive LLM question replacement await quota refresh.
2. **Hardware Microphone Walkthrough:** Live transcription was verified using a synthesized local WAV (`whisper-large-v3-turbo`), while physical microphone capture in a real browser awaits manual owner hardware testing.
3. **Docker & Disposable Postgres CI:** Docker Desktop daemon was not running on the local Windows host, so `backend/Dockerfile` runtime and `test_postgres_integration.py` await execution in CI or with Docker Desktop started.
4. **Two-Account Brevo Email Walkthrough:** Hosted forced RLS isolation across all 19 tables was verified directly against the DB, while the formal two-account Brevo email confirmation/recovery link walkthrough remains deferred.
5. **DOCX Visual Layout:** DOCX text preservation and structure were verified via `python-docx`; visual layout in Microsoft Word/LibreOffice was not inspected.
6. **OCR:** Image-only/scanned PDFs return an actionable warning rather than running OCR.
