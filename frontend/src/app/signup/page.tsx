import { CredentialsForm } from "@/features/auth/credentials-form";

export default async function SignupPage({ searchParams }: PageProps<"/signup">) {
  const { resend } = await searchParams;
  const mode = resend === "1" ? "resend" : "signup";
  return <CredentialsForm key={mode} mode={mode} />;
}
