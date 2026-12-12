import { DashboardView } from "@/features/dashboard/dashboard-view";
import { loadWorkspaceProfile } from "@/lib/auth/workspace-profile";

export default async function DashboardPage() {
  const { profile, error } = await loadWorkspaceProfile();
  return <DashboardView name={profile?.full_name ?? null} profileUnavailable={!!error} />;
}
