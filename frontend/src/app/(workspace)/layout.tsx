import type { ReactNode } from "react";
import { AppShell } from "@/components/app-shell";
import { requireWorkspaceUser } from "@/lib/auth/server";

export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({ children }: { children: ReactNode }) {
  const { user } = await requireWorkspaceUser();
  return <AppShell email={user.email ?? ""}>{children}</AppShell>;
}
