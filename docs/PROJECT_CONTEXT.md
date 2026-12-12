# Project context

RoleFit helps students, fresh graduates, and other job seekers prepare for a specific role. Candidates often struggle to understand how their experience maps to a job description, which resume changes would help, and what to practice before an interview.

## Product scope

- **Candidate profile** accepts PDF or DOCX resumes and extracts structured experience, education, skills, and achievements while preserving the original document.
- **Target role** captures a job description and derives requirements with source references.
- **RoleFit analysis** compares the profile with those requirements, identifies skill, keyword, and experience gaps, and produces a deterministic, explainable score.
- **Resume optimization** proposes changes grounded in candidate evidence. The candidate can review, edit, and approve each change.
- **Resume generation** renders approved content in ATS-friendly templates and exports PDF and DOCX.
- **Interview practice** generates role-specific mock interviews, accepts answers, and evaluates them against defined criteria.
- **Performance and history** stores resume versions, interviews, scores, reports, and improvement suggestions so users can track progress.

Recruiter workflows and payments are outside the planned product scope. Milestone 0 builds the development foundation. The product modules above are planned.

## Product principles

- Treat candidates as the owners of their resumes, revisions, and interview records.
- Never invent experience, qualifications, skills, certifications, achievements, or metrics. Keep original text and evidence available to the candidate.
- Distinguish a skill with no supporting candidate evidence from a skill supported by evidence but underrepresented in the resume. Make uncertainty visible.
- Explain scoring inputs and keep scoring reproducible for a given rubric and input version.
- Require review before incorporating AI suggestions into a generated resume.
