import type { RoleFitAnalysisResult } from "@/features/analysis/types";

/**
 * Isolated illustrative sample data for UI previews on the landing page and
 * optional dashboard demo preview. Never used as real candidate data.
 */
export const ILLUSTRATIVE_SAMPLE_ANALYSIS: RoleFitAnalysisResult = {
  id: "sample-analysis-preview",
  targetRole: "Junior Full-Stack Software Engineer",
  companyName: "Example Product Co.",
  resumeLabel: "Sample_Candidate_Resume.pdf",
  overallScore: 76,
  metrics: [
    {
      key: "skills",
      label: "Skills alignment",
      score: 82,
      summary: "TypeScript, React, and PostgreSQL appear in both your projects and the role.",
    },
    {
      key: "experience",
      label: "Experience alignment",
      score: 71,
      summary: "Internship work covers API development; production deployment is less prominent.",
    },
    {
      key: "keywords",
      label: "Keyword alignment",
      score: 74,
      summary: "Core web stack terms match; automated testing terminology is underrepresented.",
    },
    {
      key: "ats_readability",
      label: "ATS readability",
      score: 88,
      summary: "Single-column structure with standard section headings parses cleanly.",
    },
  ],
  requirements: [
    {
      id: "req-1",
      requirement: "Build accessible React and TypeScript interfaces",
      category: "matched",
      sourceExcerpt: "JD: Develop responsive front-end features using React and TypeScript.",
      candidateEvidence: "Resume (Capstone Project): Built a React + TypeScript scheduling tool.",
    },
    {
      id: "req-2",
      requirement: "Write automated integration tests for REST endpoints",
      category: "underrepresented",
      sourceExcerpt: "JD: Maintain API reliability with automated integration tests.",
      candidateEvidence: "Resume mentions Pytest in coursework, but omits endpoint test details.",
    },
    {
      id: "req-3",
      requirement: "Experience with Docker containerization in CI/CD",
      category: "missing",
      sourceExcerpt: "JD: Package services with Docker and automated CI workflows.",
    },
  ],
  recommendations: [
    {
      id: "rec-1",
      title: "Surface your Pytest API testing work under your internship",
      rationale:
        "The job description emphasizes endpoint testing. You already list Pytest in coursework—if you also wrote tests during your internship, state that explicitly.",
      evidenceSource: "Coursework & Software Engineering Intern section",
      priority: "high",
    },
    {
      id: "rec-2",
      title: "Clarify scope and team size on your capstone project",
      rationale:
        "Adding concrete technical scope (such as number of endpoints or accessibility checks run) helps reviewers evaluate your engineering depth without inventing metrics.",
      evidenceSource: "Capstone Project bullet #2",
      priority: "medium",
    },
  ],
};
