export type AlignmentDimensionKey =
  | "skills"
  | "experience"
  | "keywords"
  | "ats_readability";

export type AlignmentMetric = {
  key: AlignmentDimensionKey;
  label: string;
  score: number;
  summary: string;
};

export type RequirementCategory = "matched" | "underrepresented" | "missing";

export type RequirementItem = {
  id: string;
  requirement: string;
  category: RequirementCategory;
  sourceExcerpt: string;
  candidateEvidence?: string;
};

export type EvidenceRecommendation = {
  id: string;
  title: string;
  rationale: string;
  evidenceSource: string;
  priority: "high" | "medium";
};

export type RoleFitAnalysisResult = {
  id: string;
  targetRole: string;
  companyName?: string;
  resumeLabel: string;
  overallScore: number;
  metrics: AlignmentMetric[];
  requirements: RequirementItem[];
  recommendations: EvidenceRecommendation[];
};
