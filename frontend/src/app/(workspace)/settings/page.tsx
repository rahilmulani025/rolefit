import Link from "next/link";
import { buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { ProfileSettings, RetryProfile } from "@/features/auth/profile-settings";
import { requireWorkspaceUser } from "@/lib/auth/server";
import { loadWorkspaceProfile } from "@/lib/auth/workspace-profile";

export default async function SettingsPage() {
  const { user } = await requireWorkspaceUser();
  const { profile, error } = await loadWorkspaceProfile();

  return (
    <div className="max-w-xl space-y-6">
      <PageHeader eyebrow="Account" title="Settings" description="Manage your RoleFit profile and password." />
      {profile ? (
        <ProfileSettings email={user.email ?? ""} profile={profile} />
      ) : (
        <ErrorState
          title="Couldn’t load your profile"
          description={error ?? "Try again in a moment."}
          action={<RetryProfile />}
        />
      )}
      <Card>
        <CardHeader><CardTitle>Password</CardTitle></CardHeader>
        <CardContent>
          <Link href="/forgot-password" className={buttonClassName({ variant: "outline" })}>Request a password reset</Link>
        </CardContent>
      </Card>
    </div>
  );
}
