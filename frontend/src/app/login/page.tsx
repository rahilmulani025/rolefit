import { CredentialsForm } from "@/features/auth/credentials-form";
import { safeWorkspaceRedirect } from "@/lib/auth/redirect";

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const { next } = await searchParams;
  return <CredentialsForm mode="login" next={safeWorkspaceRedirect(next)} />;
}
