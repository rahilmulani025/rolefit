# Architecture decisions

| Decision | Rationale |
| --- | --- |
| Use one monorepo with separate application roots. | API changes and UI consumers can evolve in the same review while local setup and builds remain independent. |
| Use a modular FastAPI monolith. | Routes, business logic, storage, and provider adapters can have clear boundaries with one deployable backend. |
| Version product-facing routes under `/api/v1` and retain root liveness. | Product contracts can evolve independently of the liveness path. |
| Check connectivity in the browser and only display it in development. | The indicator measures the same origin and network path used by the actual browser client. |
| Require explicit CORS origins; enable API docs in development. | Local integration stays convenient and other environments have deliberate configuration. |
| Track npm and uv lockfiles. | Local development and CI can install the same resolved versions using independent toolchains. |
| Use the repository-level agent guide for both apps. | Next.js agent-file generation is disabled to keep instructions in the shared guide. |
| Keep provider calls behind server-side adapters and scoring deterministic. | Provider changes can be contained and users can reproduce a score for a given rubric and inputs. |
| Keep original resume documents and version derived records. | Users can trace suggestions and exports to the evidence used to produce them. |
| Use Supabase SSR with Next.js Proxy and request-scoped verification. | Cookie refresh and protected rendering use the supported Next.js 16 integration. |
| Verify bearer signatures through the project's Auth server. | The backend supports both asymmetric and legacy signing without storing a JWT secret. |
| Keep email proof in a URL fragment until a user submits it. | The one-time Supabase proof stays out of HTTP URLs and automated link visits do not redeem it. |
| Disable Next.js development logging of Server Function arguments. | Confirmation and recovery calls carry one-time email tokens and password values. |
| Use a restricted PostgreSQL runtime login and a separate Alembic operator login. | Explicit ownership filters and RLS enforce the same verified subject without handing schema privileges to the app. |
| Create profiles lazily after verified authentication. | Concurrent initial requests can safely converge on one record, and verification remains independent of profile setup. |
| Configure the private bucket through Supabase and version its access policy in Alembic. | Storage manages buckets and objects, while the repository keeps the ownership policy reproducible. |
| Authorize private Storage operations with the verified user's bearer token and RLS rather than requiring a service-role key. | Keeps privileged service-role credentials out of the API runtime and enforces owner prefix checks directly in Supabase Storage RLS. |
| Parse and validate uploads synchronously before storage upload, with compensating delete on DB failure. | Rejects invalid/corrupted/encrypted files before consuming storage and prevents orphan storage objects or database records. |
| Pass JSON schemas in system instructions with JSON-object mode on Groq (`openai/gpt-oss-120b`) and Gemini (`gemini-3.5-flash`), validated server-side with Pydantic. | Gemini's grammar compiler rejects schemas with large array bounds; server-side Pydantic validation + evidence grounding provides strict, consistent enforcement across both providers. |
| Stage regenerated AI profiles in `pending_ai_profile_data` when a profile has been user-corrected or confirmed. | Preserves user edits and prevents accidental overwrite until the candidate explicitly accepts the new AI draft. |
| Store an immutable `candidate_profile_snapshot` and `source_fingerprint` on every `analyses` record. | Historical RoleFit scores remain reproducible and never silently mutate when the candidate later edits their profile. |
| Normalize effective weights when any scoring component is not assessable (`null`), rather than assigning zero. | Prevents penalizing candidates when a job description omits skills, keywords, or experience criteria. |
| Store targeted section/entry-level optimization recommendations (`optimization_recommendations`) and rebuild `current_document` deterministically from `baseline_document` + accepted/edited items, rather than letting the LLM rewrite the full resume. | Prevents silent hallucinations, supports undo/reset/conflict resolution via `revision`, and keeps the original resume and baseline draft immutable. |
| Keep `ats_readability` provisional/unchanged during M6 draft score comparison (`use_ai_semantic=False`) using identical effective weights from the baseline analysis. | Ensures before-vs-after draft comparisons reflect real keyword/skill surfacing without introducing LLM variance or pretending a JSON draft is a rendered PDF/DOCX (M7). |
| Generate PDF and DOCX files on demand using ReportLab (`reportlab_v1`) and `python-docx` (`python_docx_v1`) with Base-14 PDF fonts, rather than headless-browser HTML screenshots or committing third-party font binaries. | Guarantees selectable machine-readable PDFs, deterministic pagination, zero unlicensed font redistribution, and fast server-side rendering without external conversion services. |
| Store builder template/formatting settings (`resume_designs`) and export audit metadata (`resume_exports`) separately from immutable `resume_versions`. | Allows users to iterate on layout and download formats without mutating historical content snapshots; content edits explicitly save as a new `ResumeVersion`. |
| Keep `expected_concepts` and `evaluation_criteria` strictly server-side in `interview_questions` (excluded from `PublicInterviewQuestionResponse`) and expose them only via `get_evaluation_input_bundle` for M9. | Prevents leaking answer keys or grading rubrics during live practice while keeping completed sessions ready for M9 evaluation. |
| Close database read transactions before invoking `AIService` for interview question and follow-up generation, and serialize responses before `session.commit()`. | Avoids holding database connections open during external LLM latency and prevents post-commit RLS `ObjectDeletedError` on expired ORM objects. |
