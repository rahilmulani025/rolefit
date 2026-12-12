"use client";

import Link from "next/link";
import { useRef, useState, type FormEvent } from "react";
import { AuthShell } from "@/components/auth/auth-shell";
import { PasswordInput } from "@/components/auth/password-input";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { confirmEmail, setRecoveredPassword, type EmailActionResult } from "@/features/auth/email-actions";

export function EmailLinkForm({ recovery = false }: { recovery?: boolean }) {
  const hash = useRef<string | null>(null);
  const inFlight = useRef(false);
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<EmailActionResult>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;

    if (hash.current === null) {
      hash.current = new URLSearchParams(window.location.hash.slice(1)).get("token_hash") ?? "";
      window.history.replaceState(window.history.state, "", window.location.pathname);
    }
    const form = new FormData(event.currentTarget);
    inFlight.current = true;
    setResult(undefined);
    setPending(true);
    try {
      const outcome = recovery
        ? await setRecoveredPassword(hash.current, String(form.get("password") ?? ""), String(form.get("confirmation") ?? ""))
        : await confirmEmail(hash.current);
      setResult(outcome);
      if (outcome.ok || outcome.expired) hash.current = "";
    } catch {
      setResult({ ok: false, message: "Check your connection and try again." });
    } finally {
      setPending(false);
      inFlight.current = false;
    }
  }

  return (
    <AuthShell
      title={result?.ok ? (recovery ? "Password updated" : "Email verified") : (recovery ? "Reset your password" : "Verify your email")}
      description={result?.ok
        ? (recovery ? "You can now sign in with your new password." : "Continue to your RoleFit workspace.")
        : (recovery ? "Choose a new password using the link from your recovery email." : "Use the confirmation link from your registration email.")}
      footerText="Back to"
      footerLinkHref="/login"
      footerLinkLabel="Sign in"
    >
      {result?.ok ? (
        <Link className="text-sm font-semibold text-navy underline" href={recovery ? "/login" : "/dashboard"}>
          {recovery ? "Sign in with your new password" : "Open your workspace"}
        </Link>
      ) : (
        <form method="post" className="space-y-4" onSubmit={submit} noValidate>
          {recovery && !result?.expired && (
            <>
              <PasswordInput label="New password" name="password" autoComplete="new-password" hint="Use at least 8 characters." required />
              <PasswordInput label="Confirm password" name="confirmation" autoComplete="new-password" required />
            </>
          )}
          {result && !result.ok && (
            <ErrorState title="Couldn’t continue" description={result.message} action={result.expired && (
              <Link className="text-sm font-semibold underline" href={recovery ? "/forgot-password" : "/signup?resend=1"}>
                {recovery ? "Request a recovery email" : "Request a new verification email"}
              </Link>
            )} />
          )}
          {!result?.expired && (
            <Button type="submit" size="lg" loading={pending} className="w-full">
              {recovery ? "Update password" : "Verify email"}
            </Button>
          )}
        </form>
      )}
    </AuthShell>
  );
}
