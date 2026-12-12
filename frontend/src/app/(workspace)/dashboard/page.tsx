import { DashboardView } from "@/features/dashboard/dashboard-view";
import { requireWorkspaceUser } from "@/lib/auth/server";
import { loadWorkspaceProfile } from "@/lib/auth/workspace-profile";
import { listResumes, type Resume } from "@/services/resumes";

export default async function DashboardPage() {
  const [{ profile, error: profileError }, { client }] = await Promise.all([
    loadWorkspaceProfile(),
    requireWorkspaceUser(),
  ]);

  let resumeTotal = 0;
  let recentResumes: Resume[] = [];
  let resumesUnavailable = false;

  try {
    const { data } = await client.auth.getSession();
    const token = data.session?.access_token ?? "";
    if (token) {
      const list = await listResumes(token, { limit: 3, offset: 0 });
      resumeTotal = list.total;
      recentResumes = list.items;
    } else {
      resumesUnavailable = true;
    }
  } catch {
    resumesUnavailable = true;
  }

  return (
    <DashboardView
      name={profile?.full_name ?? null}
      profileUnavailable={!!profileError}
      resumeTotal={resumeTotal}
      recentResumes={recentResumes}
      resumesUnavailable={resumesUnavailable}
    />
  );
}
