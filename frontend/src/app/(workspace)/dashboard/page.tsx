import { DashboardView } from "@/features/dashboard/dashboard-view";
import { requireWorkspaceUser } from "@/lib/auth/server";
import { loadWorkspaceProfile } from "@/lib/auth/workspace-profile";
import { listAnalyses, type AnalysisSummaryItem } from "@/services/analyses";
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

  try {
    const { data } = await client.auth.getSession();
    const token = data.session?.access_token ?? "";
    if (token) {
      const [resList, anaList] = await Promise.allSettled([
        listResumes(token, { limit: 3, offset: 0 }),
        listAnalyses(token, { limit: 3, offset: 0 }),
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
    />
  );
}
