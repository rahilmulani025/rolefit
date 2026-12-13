# RoleFit Final Demonstration Script (8–12 Minutes)

1. **Introduction (1 min):** Present RoleFit (*Align. Optimize. Prepare.*), emphasizing honest evidence-grounded preparation (never fabricating candidate claims).
2. **Authentication & Workspace (1 min):** Log in with the authorized demo account and show `/dashboard`.
3. **Resume Processing & Profile (2 min):** Open `/resumes` and `/resumes/[id]/profile` to show extracted sections, source-evidence references, and confirmed profile state.
4. **Job Analysis & Deterministic Scoring (2 min):** Open `/analysis/[id]` to explain matched, partial, underrepresented, and not-evidenced requirements plus deterministic component weights.
5. **Optimization & ATS Export (2 min):** Show `/optimization/[id]` and `/builder/[versionId]`; preview and export a Classic/Modern/Graduate PDF or DOCX.
6. **Voice & Adaptive Mock Interview (2 min):** Open `/interviews/new`, show Job Analysis / Resume Profile / Role-Only modes, Voice + TTS preferences, and Adaptive Difficulty; show `/interviews/[id]` with `Read question aloud` and `VoiceRecorder`.
7. **Evaluation, Performance & Architecture (2 min):** Show `/interviews/[id]/summary`, `/interviews/[id]/report`, and `/performance` (with `Practice this topic` -> `/interviews/new?topic=...`), plus forced RLS & privacy safeguards.

**Contingency Note (Provider Quota):** If Groq LLM is rate-limited during live demonstration, show the pre-verified saved session (`e9be91a9-5a75-45fc-964a-717c8d343105`), explain the graceful retry state (`59201379-7877-4787-a522-a8892ad13e9e`), and clearly label any cached/mocked results rather than presenting them as newly generated live responses.
