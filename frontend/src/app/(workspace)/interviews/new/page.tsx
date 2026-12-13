"use client";

import { ArrowLeft, ArrowRight, Info, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { getClientAccessToken } from "@/lib/auth/session-token";
import { listAnalyses, type AnalysisSummaryItem } from "@/services/analyses";
import {
  getCandidateProfileForResume,
  type CandidateProfile,
} from "@/services/candidate-profiles";
import {
  createInterviewSession,
  formatInterviewError,
  type ContextType,
  type DifficultyLevel,
  type InterviewType,
  type PracticeMode,
} from "@/services/interviews";
import { listResumes, type Resume } from "@/services/resumes";

type ResumeWithProfile = {
  resume: Resume;
  profile: CandidateProfile;
};

function NewInterviewWizardInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const preselectedAnalysisId = searchParams.get("analysisId");
  const preselectedProfileId = searchParams.get("profileId");
  const preselectedTopic = searchParams.get("topic");

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [loading, setLoading] = useState(true);
  const [analyses, setAnalyses] = useState<AnalysisSummaryItem[]>([]);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [resumeProfiles, setResumeProfiles] = useState<ResumeWithProfile[]>([]);

  const [contextType, setContextType] = useState<ContextType>(
    preselectedProfileId
      ? "resume_profile"
      : preselectedTopic
        ? "role_only"
        : "job_analysis",
  );
  const [analysisId, setAnalysisId] = useState<string>(preselectedAnalysisId ?? "");
  const [candidateProfileId, setCandidateProfileId] = useState<string>(preselectedProfileId ?? "");
  const [focusTopic, setFocusTopic] = useState(preselectedTopic ?? "");
  const [targetRole, setTargetRole] = useState(
    preselectedTopic ? `Topic Practice: ${preselectedTopic}` : "",
  );
  const [company, setCompany] = useState("");
  const [jobDescription, setJobDescription] = useState(
    preselectedTopic
      ? `Focused practice on ${preselectedTopic}. Include conceptual and practical questions.`
      : "",
  );

  const [interviewType, setInterviewType] = useState<InterviewType>("mixed");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("intermediate");
  const [questionCount, setQuestionCount] = useState<5 | 10 | 15 | 20>(10);
  const [practiceMode, setPracticeMode] = useState<PracticeMode>("self_paced");
  const [adaptiveFollowups, setAdaptiveFollowups] = useState(true);
  const [defaultInputMode, setDefaultInputMode] = useState<"text" | "voice">("text");
  const [readQuestionsAloud, setReadQuestionsAloud] = useState(false);
  const [speechRate, setSpeechRate] = useState(1.0);
  const [consent, setConsent] = useState(false);
  const [adaptiveConsent, setAdaptiveConsent] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          listAnalyses(token, { limit: 20, offset: 0 }),
          listResumes(token, { limit: 20, offset: 0 }),
        ]),
      )
      .then(async ([anaRes, resRes]) => {
        if (cancelled) return;
        setAnalyses(anaRes.items);
        setResumes(resRes.items);

        const token = await getClientAccessToken();
        const profileResults = await Promise.all(
          resRes.items.slice(0, 10).map(async (r) => {
            try {
              const profile = await getCandidateProfileForResume(token, r.id);
              return { resume: r, profile };
            } catch {
              return null;
            }
          }),
        );
        if (cancelled) return;
        const loadedProfiles = profileResults.filter(
          (item): item is ResumeWithProfile => item !== null,
        );
        setResumeProfiles(loadedProfiles);

        if (preselectedProfileId) {
          setContextType("resume_profile");
          setCandidateProfileId(preselectedProfileId);
        } else if (preselectedTopic) {
          setContextType("role_only");
        } else if (preselectedAnalysisId) {
          setContextType("job_analysis");
          setAnalysisId(preselectedAnalysisId);
        } else if (anaRes.items.length > 0) {
          setContextType("job_analysis");
          setAnalysisId(anaRes.items[0].id);
        } else if (loadedProfiles.length > 0) {
          setContextType("resume_profile");
          setCandidateProfileId(loadedProfiles[0].profile.id);
        } else {
          setContextType("role_only");
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(formatInterviewError(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [preselectedAnalysisId, preselectedProfileId, preselectedTopic]);

  const selectedAnalysis = analyses.find((a) => a.id === analysisId) ?? null;
  const selectedResumeProfile =
    resumeProfiles.find((rp) => rp.profile.id === candidateProfileId) ?? null;

  function canProceedStep1(): boolean {
    if (contextType === "job_analysis") return Boolean(analysisId);
    if (contextType === "resume_profile") return Boolean(candidateProfileId);
    if (contextType === "role_only") return targetRole.trim().length >= 2;
    return false;
  }

  async function handleCreateInterview() {
    if (!consent || submitting) return;
    if (difficulty === "adaptive" && !adaptiveConsent) return;
    setSubmitting(true);
    setError(null);
    try {
      const token = await getClientAccessToken();
      const session = await createInterviewSession(token, {
        context_type: contextType,
        analysis_id: contextType === "job_analysis" ? analysisId : null,
        candidate_profile_id: contextType === "resume_profile" ? candidateProfileId : null,
        target_role: contextType === "job_analysis" ? null : targetRole.trim() || null,
        company: contextType === "job_analysis" ? null : company.trim() || null,
        job_description: contextType === "job_analysis" ? null : jobDescription.trim() || null,
        focus_topic: focusTopic.trim() || null,
        interview_type: interviewType,
        difficulty,
        primary_question_count: questionCount,
        practice_mode: practiceMode,
        adaptive_followups_enabled: adaptiveFollowups,
        max_followups: adaptiveFollowups ? 3 : 0,
        adaptive_difficulty_consent: difficulty === "adaptive" ? adaptiveConsent : false,
        voice_preferences: {
          input_mode: defaultInputMode,
          read_questions_aloud: readQuestionsAloud,
          speech_language: "en-US",
          speech_rate: speechRate,
          require_transcript_review: true,
        },
        external_processing_consent: true,
      });
      router.push(`/interviews/${session.id}`);
    } catch (err) {
      setError(formatInterviewError(err));
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <Link
          href="/interviews"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Mock Interviews</span>
        </Link>
      </div>

      <PageHeader
        eyebrow={`Step ${step} of 3`}
        title="Configure Mock Interview"
        description="Choose your interview context, question style, and practice mode. Questions are grounded in your verified profile and target role."
      />

      {error && <ErrorState title="Configuration error" description={error} />}

      {step === 1 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Step 1: Select Interview Context</CardTitle>
            <CardDescription>
              Job-analysis mode provides the most personalized questions based on your confirmed
              profile and role gaps.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="grid gap-3 sm:grid-cols-3">
              <button
                type="button"
                onClick={() => setContextType("job_analysis")}
                disabled={analyses.length === 0}
                className={`cursor-pointer rounded-lg border p-3.5 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
                  contextType === "job_analysis"
                    ? "border-teal bg-teal/5 ring-1 ring-teal"
                    : "border-line bg-surface hover:border-navy/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-navy">Job Analysis</span>
                  <Badge tone="teal">Recommended</Badge>
                </div>
                <p className="mt-1 text-xs text-muted">
                  Uses a completed analysis ({analyses.length} available) with matched skills and
                  gaps.
                </p>
              </button>

              <button
                type="button"
                onClick={() => setContextType("resume_profile")}
                disabled={resumeProfiles.length === 0}
                className={`cursor-pointer rounded-lg border p-3.5 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
                  contextType === "resume_profile"
                    ? "border-teal bg-teal/5 ring-1 ring-teal"
                    : "border-line bg-surface hover:border-navy/40"
                }`}
              >
                <span className="font-semibold text-navy">Resume Profile</span>
                <p className="mt-1 text-xs text-muted">
                  Uses a confirmed candidate profile ({resumeProfiles.length} available) without a
                  job analysis.
                </p>
              </button>

              <button
                type="button"
                onClick={() => {
                  setContextType("role_only");
                  if (interviewType === "project_based" || interviewType === "resume_based") {
                    setInterviewType("mixed");
                  }
                }}
                className={`cursor-pointer rounded-lg border p-3.5 text-left transition-colors ${
                  contextType === "role_only"
                    ? "border-teal bg-teal/5 ring-1 ring-teal"
                    : "border-line bg-surface hover:border-navy/40"
                }`}
              >
                <span className="font-semibold text-navy">Role-Only Practice</span>
                <p className="mt-1 text-xs text-muted">
                  Practice for any target role without using a resume ({resumes.length} resume(s) on
                  file).
                </p>
              </button>
            </div>

            {contextType === "resume_profile" && resumeProfiles.length > 0 && (
              <div className="space-y-3">
                <div>
                  <label htmlFor="iv-profile" className="mb-1.5 block text-xs font-medium text-navy">
                    Select resume &amp; candidate profile
                  </label>
                  <select
                    id="iv-profile"
                    value={candidateProfileId}
                    onChange={(e) => setCandidateProfileId(e.target.value)}
                    className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
                  >
                    {resumeProfiles.map(({ resume, profile }) => (
                      <option key={profile.id} value={profile.id}>
                        {resume.display_name} — Status: {profile.review_status}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="iv-rp-role" className="mb-1 block text-xs font-medium text-navy">
                    Target job role (optional)
                  </label>
                  <Input
                    id="iv-rp-role"
                    placeholder="e.g., Backend Engineer (defaults to your profile role)"
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                  />
                </div>
              </div>
            )}

            {contextType === "job_analysis" && analyses.length > 0 && (
              <div>
                <label htmlFor="iv-analysis" className="mb-1.5 block text-xs font-medium text-navy">
                  Select completed job analysis
                </label>
                <select
                  id="iv-analysis"
                  value={analysisId}
                  onChange={(e) => setAnalysisId(e.target.value)}
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
                >
                  {analyses.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.role_title}
                      {a.company_name ? ` — ${a.company_name}` : ""} (
                      {a.overall_score !== null ? `${a.overall_score.toFixed(1)}%` : "N/A"})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {contextType === "role_only" && (
              <div className="space-y-3">
                <div>
                  <label htmlFor="iv-role" className="mb-1 block text-xs font-medium text-navy">
                    Target job role *
                  </label>
                  <Input
                    id="iv-role"
                    placeholder="e.g., Backend Engineer"
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                  />
                </div>
                <div>
                  <label htmlFor="iv-company" className="mb-1 block text-xs font-medium text-navy">
                    Company (optional)
                  </label>
                  <Input
                    id="iv-company"
                    placeholder="e.g., Acme Labs"
                    value={company}
                    onChange={(e) => setCompany(e.target.value)}
                  />
                </div>
                <div>
                  <label htmlFor="iv-jd" className="mb-1 block text-xs font-medium text-navy">
                    Job description (optional)
                  </label>
                  <Textarea
                    id="iv-jd"
                    rows={4}
                    placeholder="Paste key responsibilities or requirements..."
                    value={jobDescription}
                    onChange={(e) => setJobDescription(e.target.value)}
                  />
                </div>
              </div>
            )}

            {focusTopic.trim() && (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-teal/30 bg-teal/5 px-3 py-2 text-xs">
                <span>
                  <strong className="text-navy">Targeted topic:</strong> {focusTopic}
                </span>
                <button
                  type="button"
                  onClick={() => setFocusTopic("")}
                  className="cursor-pointer text-muted hover:text-navy"
                >
                  Clear
                </button>
              </div>
            )}

            <div className="flex justify-end pt-2">
              <Button
                variant="primary"
                size="md"
                disabled={!canProceedStep1()}
                onClick={() => setStep(2)}
                rightIcon={<ArrowRight className="size-4" />}
              >
                Next: Configure Interview
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 2 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Step 2: Configure Interview Style</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="iv-type" className="mb-1.5 block font-medium text-navy">
                  Interview type
                </label>
                <select
                  id="iv-type"
                  value={interviewType}
                  onChange={(e) => setInterviewType(e.target.value as InterviewType)}
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="mixed">Mixed (Recommended)</option>
                  <option value="technical">Technical</option>
                  <option value="behavioral">Behavioral</option>
                  <option value="role_specific">Role-Specific</option>
                  {contextType !== "role_only" && (
                    <>
                      <option value="project_based">Project-Based</option>
                      <option value="resume_based">Resume-Based</option>
                    </>
                  )}
                </select>
              </div>

              <div>
                <label htmlFor="iv-difficulty" className="mb-1.5 block font-medium text-navy">
                  Difficulty level
                </label>
                <select
                  id="iv-difficulty"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="beginner">Beginner (Fundamentals)</option>
                  <option value="intermediate">Intermediate (Applied)</option>
                  <option value="advanced">Advanced (Architecture & Trade-offs)</option>
                  <option value="adaptive">Adaptive</option>
                </select>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="iv-count" className="mb-1.5 block font-medium text-navy">
                  Primary questions
                </label>
                <select
                  id="iv-count"
                  value={questionCount}
                  onChange={(e) =>
                    setQuestionCount(Number.parseInt(e.target.value, 10) as 5 | 10 | 15 | 20)
                  }
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value={5}>5 questions (~15 min est.)</option>
                  <option value={10}>10 questions (~30 min est.)</option>
                  <option value={15}>15 questions (~45 min est.)</option>
                  <option value={20}>20 questions (~60 min est.)</option>
                </select>
              </div>

              <div>
                <label htmlFor="iv-mode" className="mb-1.5 block font-medium text-navy">
                  Practice mode
                </label>
                <select
                  id="iv-mode"
                  value={practiceMode}
                  onChange={(e) => setPracticeMode(e.target.value as PracticeMode)}
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="self_paced">Self-Paced Practice</option>
                  <option value="simulated">Simulated Mock Interview</option>
                </select>
              </div>
            </div>

            <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-line bg-canvas p-3">
              <input
                type="checkbox"
                checked={adaptiveFollowups}
                onChange={(e) => setAdaptiveFollowups(e.target.checked)}
                className="mt-0.5 size-4 accent-teal"
              />
              <div>
                <span className="font-semibold text-navy">Enable adaptive follow-up questions</span>
                <p className="mt-0.5 text-muted">
                  Allows up to 3 bounded follow-up questions per session based on your submitted
                  answers.
                </p>
              </div>
            </label>

            <div className="grid gap-3 rounded-lg border border-line bg-canvas p-3 sm:grid-cols-3">
              <div>
                <label htmlFor="iv-input-mode" className="mb-1 block font-medium text-navy">
                  Default answer mode
                </label>
                <select
                  id="iv-input-mode"
                  value={defaultInputMode}
                  onChange={(e) => setDefaultInputMode(e.target.value as "text" | "voice")}
                  className="w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                >
                  <option value="text">Text input</option>
                  <option value="voice">Voice recording + transcript</option>
                </select>
              </div>
              <div>
                <label htmlFor="iv-speech-rate" className="mb-1 block font-medium text-navy">
                  Question speech speed
                </label>
                <select
                  id="iv-speech-rate"
                  value={speechRate}
                  onChange={(e) => setSpeechRate(Number(e.target.value))}
                  className="w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                >
                  <option value={0.85}>0.85x (Slower)</option>
                  <option value={1}>1.0x (Normal)</option>
                  <option value={1.2}>1.2x (Faster)</option>
                </select>
              </div>
              <label className="flex cursor-pointer items-center gap-2 pt-4">
                <input
                  type="checkbox"
                  checked={readQuestionsAloud}
                  onChange={(e) => setReadQuestionsAloud(e.target.checked)}
                  className="size-4 accent-teal"
                />
                <span className="font-medium text-navy">Auto-read questions aloud</span>
              </label>
            </div>

            <div className="flex items-center justify-between pt-2">
              <Button variant="outline" size="md" onClick={() => setStep(1)}>
                Back
              </Button>
              <Button
                variant="primary"
                size="md"
                onClick={() => setStep(3)}
                rightIcon={<ArrowRight className="size-4" />}
              >
                Next: Review & Consent
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 3 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Step 3: Review & External AI Disclosure</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="rounded-lg border border-line bg-canvas p-4 space-y-1.5">
              <p>
                <span className="font-semibold text-navy">Context: </span>
                {contextType === "job_analysis" && selectedAnalysis
                  ? `Job Analysis — ${selectedAnalysis.role_title}${selectedAnalysis.company_name ? ` (${selectedAnalysis.company_name})` : ""}`
                  : contextType === "resume_profile" && selectedResumeProfile
                    ? `Resume Profile — ${selectedResumeProfile.resume.display_name}`
                    : `Role-Only — ${targetRole}${company ? ` (${company})` : ""}`}
              </p>
              {focusTopic.trim() && (
                <p>
                  <span className="font-semibold text-navy">Targeted topic: </span>
                  {focusTopic.trim()}
                </p>
              )}
              <p>
                <span className="font-semibold text-navy">Configuration: </span>
                {interviewType.replace(/_/g, " ")} · {difficulty} · {questionCount} primary
                questions (~{questionCount * 3} min estimated) ·{" "}
                {practiceMode.replace(/_/g, " ")} · Default input: {defaultInputMode}
              </p>
              <p>
                <span className="font-semibold text-navy">Adaptive follow-ups: </span>
                {adaptiveFollowups ? "Enabled (max 3 per session)" : "Disabled"}
              </p>
            </div>

            <div className="flex items-start gap-2 rounded-lg border border-line bg-surface p-3 text-muted">
              <Info className="mt-0.5 size-4 shrink-0 text-navy" aria-hidden="true" />
              <p>
                RoleFit sends minimized role and qualification context (excluding personal contact
                information) to the configured AI provider to generate tailored questions. If
                adaptive follow-ups or adaptive difficulty are enabled, submitted answers may also
                be assessed during the session.
              </p>
            </div>

            {difficulty === "adaptive" && (
              <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-teal/30 bg-teal/5 p-3 text-ink">
                <input
                  type="checkbox"
                  checked={adaptiveConsent}
                  onChange={(e) => setAdaptiveConsent(e.target.checked)}
                  disabled={submitting}
                  className="mt-0.5 size-4 accent-teal"
                />
                <span>
                  I understand adaptive difficulty performs formative AI assessments on my submitted
                  answers during the interview to adjust future unattempted questions.
                </span>
              </label>
            )}

            <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-line bg-canvas p-3 text-ink">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                disabled={submitting}
                className="mt-0.5 size-4 accent-teal"
              />
              <span>
                I consent to sending my sanitized interview context (and submitted answers for
                follow-ups) to RoleFit&apos;s external AI provider.
              </span>
            </label>

            <div className="flex items-center justify-between pt-2">
              <Button
                variant="outline"
                size="md"
                disabled={submitting}
                onClick={() => setStep(2)}
              >
                Back
              </Button>
              <Button
                variant="primary"
                size="md"
                loading={submitting}
                disabled={!consent || (difficulty === "adaptive" && !adaptiveConsent) || submitting}
                onClick={() => void handleCreateInterview()}
                leftIcon={<Sparkles className="size-4" />}
              >
                Start Interview
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export default function NewInterviewPage() {
  return (
    <Suspense fallback={<SkeletonCard />}>
      <NewInterviewWizardInner />
    </Suspense>
  );
}
