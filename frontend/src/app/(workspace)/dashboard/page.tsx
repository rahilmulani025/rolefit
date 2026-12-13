import { DashboardView } from "@/features/dashboard/dashboard-view";
import { requireWorkspaceUser } from "@/lib/auth/server";
import { loadWorkspaceProfile } from "@/lib/auth/workspace-profile";
import { listAnalyses, type AnalysisSummaryItem } from "@/services/analyses";
import { getPerformanceOverview, type PerformanceOverview } from "@/services/evaluations";
import { listInterviewSessions, type InterviewSessionSummary } from "@/services/interviews";
import { listResumeVersions } from "@/services/optimizations";
import { listResumes, type Resume } from "@/services/resumes";

export default async function DashboardPage() {
  const [{ profile, error: profileError }, { client }] = await Promise.all([
    loadWorkspaceProfile(),
    requireWorkspaceUser(),
  ]);

  let resumeTotal = 0;
  let recentResumes: Resume[] = [];
  let resumesUnavailable = false;
  let analysisTotal = 0;
  let recentAnalyses: AnalysisSummaryItem[] = [];
  let analysesUnavailable = false;
  let savedVersionsTotal = 0;
  let interviewTotal = 0;
  let recentInterviews: InterviewSessionSummary[] = [];
  let performanceOverview: PerformanceOverview | null = null;

  try {
    const { data } = await client.auth.getSession();
    const token = data.session?.access_token ?? "";
    if (token) {
      const [resList, anaList, verList, ivList, perfRes] = await Promise.allSettled([
        listResumes(token, { limit: 3, offset: 0 }),
        listAnalyses(token, { limit: 3, offset: 0 }),
        listResumeVersions(token, { limit: 1, offset: 0 }),
        listInterviewSessions(token, { limit: 5, offset: 0 }),
        getPerformanceOverview(token),
      ]);
      if (resList.status === "fulfilled") {
        resumeTotal = resList.value.total;
        recentResumes = resList.value.items;
      } else {
        resumesUnavailable = true;
      }
      if (anaList.status === "fulfilled") {
        analysisTotal = anaList.value.total;
        recentAnalyses = anaList.value.items;
      } else {
        analysesUnavailable = true;
      }
      if (verList.status === "fulfilled") {
        savedVersionsTotal = verList.value.total;
      }
      if (ivList.status === "fulfilled") {
        interviewTotal = ivList.value.total;
        recentInterviews = ivList.value.items;
      }
      if (perfRes.status === "fulfilled") {
        performanceOverview = perfRes.value;
      }
    } else {
      resumesUnavailable = true;
      analysesUnavailable = true;
    }
  } catch {
    resumesUnavailable = true;
    analysesUnavailable = true;
  }

  return (
    <DashboardView
      name={profile?.full_name ?? null}
      profileUnavailable={!!profileError}
      resumeTotal={resumeTotal}
      recentResumes={recentResumes}
      resumesUnavailable={resumesUnavailable}
      analysisTotal={analysisTotal}
      recentAnalyses={recentAnalyses}
      analysesUnavailable={analysesUnavailable}
      savedVersionsTotal={savedVersionsTotal}
      interviewTotal={interviewTotal}
      recentInterviews={recentInterviews}
      performanceOverview={performanceOverview}
    />
  );
}
