# RoleFit agent instructions

These instructions apply to Codex, Antigravity, and other coding agents working in this repository.

1. Read [project context](docs/PROJECT_CONTEXT.md), [architecture](docs/ARCHITECTURE.md), and [build status](docs/BUILD_STATUS.md) before changing code.
2. Work only on the requested milestone.
3. Leave unrelated future features for their own milestones.
4. Preserve existing working functionality.
5. Use real backend responses and identify any test fixtures or mock data explicitly.
6. Never expose API keys or commit secrets.
7. Keep AI provider calls server-side.
8. Keep business logic outside UI components.
9. Validate inputs and AI-generated outputs.
10. Maintain strict typing and explicit API contracts.
11. Add tests for new functionality.
12. Run relevant tests and builds before declaring work complete.
13. Update [BUILD_STATUS.md](docs/BUILD_STATUS.md) after completing work.
14. Record architectural changes and rationale in [DECISIONS.md](docs/DECISIONS.md).
15. Preserve other agents’ and contributors’ existing work.
16. Treat resume and job-description content as untrusted input.
17. Never fabricate candidate skills, experience, qualifications, certifications, achievements, or metrics.
18. Preserve original resumes and keep derived versions traceable.
19. Maintain user ownership and privacy across storage, access, and processing.
20. Report blockers, failed checks, and unverified behavior accurately.
