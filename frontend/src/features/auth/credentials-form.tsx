"use client";

import Link from "next/link";
import { useRef, useState, type FormEvent } from "react";
import { AuthShell } from "@/components/auth/auth-shell";
import { PasswordInput } from "@/components/auth/password-input";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { browserAuth } from "@/lib/auth/browser";
import { authRedirect } from "@/lib/auth/config";
import { authMessage, emailValid, passwordError, unexpectedAuthMessage } from "@/lib/auth/form";

const content = {
  login: {
    title: "Sign in to RoleFit",
    description: "Access your saved resumes, role analyses, and interview preparation.",
    footerText: "New to RoleFit?",
    footerLinkHref: "/signup",
    footerLinkLabel: "Create an account",
    action: "Sign in",
  },
  signup: {
    title: "Create your RoleFit account",
    description: "Start organizing your resumes, target roles, and interview preparation.",
    footerText: "Already have an account?",
    footerLinkHref: "/login",
    footerLinkLabel: "Sign in",
    action: "Create account",
  },
  recovery: {
    title: "Recover your account",
    description: "Enter the email address you use for RoleFit.",
    footerText: "Remember your password?",
    footerLinkHref: "/login",
    footerLinkLabel: "Sign in",
    action: "Send recovery email",
  },
  resend: {
    title: "Resend verification email",
    description: "Enter the email address you used to register.",
    footerText: "Already verified?",
    footerLinkHref: "/login",
    footerLinkLabel: "Sign in",
    action: "Send verification email",
  },
} as const;

type Mode = keyof typeof content;
type Field = "email" | "password" | "name";

export function CredentialsForm({ mode, next = "/dashboard" }: { mode: Mode; next?: string }) {
  const copy = content[mode];
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [notice, setNotice] = useState<string>();
  const [complete, setComplete] = useState(false);
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;

    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    const password = String(form.get("password") ?? "");
    const name = String(form.get("fullName") ?? "").trim();
    const invalid: Partial<Record<Field, string>> = {};
    if (!emailValid(email)) invalid.email = "Enter a valid email address.";
    if (mode === "login" && !password) invalid.password = "Enter your password.";
    if (mode === "signup") {
      if (name.length < 2 || name.length > 100) invalid.name = "Enter a name with 2 to 100 characters.";
      const error = passwordError(password);
      if (error) invalid.password = error;
    }
    setErrors(invalid);
    setNotice(undefined);
    if (Object.keys(invalid).length) return;

    inFlight.current = true;
    setPending(true);
    try {
      const { auth } = browserAuth();
      if (mode === "login") {
        const { data, error } = await auth.signInWithPassword({ email, password });
        if (error) setNotice(authMessage(error, "Sign-in failed. Try again."));
        else if (data.session) window.location.replace(next);
        else setNotice("A session could not be established. Try again.");
      } else if (mode === "signup") {
        const { data, error } = await auth.signUp({
          email, password, options: { data: { full_name: name }, emailRedirectTo: authRedirect("/auth/confirm") },
        });
        if (error && !["user_already_exists", "email_exists"].includes(error.code ?? "")) {
          setNotice(authMessage(error, "Registration could not be completed. Try again."));
        } else if (data.session) {
          window.location.replace("/dashboard");
        } else {
          setComplete(true);
        }
      } else {
        const { error } = mode === "resend"
          ? await auth.resend({ type: "signup", email, options: { emailRedirectTo: authRedirect("/auth/confirm") } })
          : await auth.resetPasswordForEmail(email, { redirectTo: authRedirect("/reset-password") });
        if (error && (!error.status || error.status >= 500)) {
          setNotice(authMessage(error, "Recovery is temporarily unavailable."));
        } else {
          setComplete(true);
        }
      }
    } catch (error) {
      setNotice(unexpectedAuthMessage(error));
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return (
    <AuthShell
      title={complete ? "Check your inbox" : copy.title}
      description={complete
        ? mode !== "recovery"
          ? "If registration can proceed for that address, you’ll receive a link to verify your email."
          : "If an account exists for that address, you’ll receive a password reset link."
        : copy.description}
      footerText={copy.footerText}
      footerLinkHref={copy.footerLinkHref}
      footerLinkLabel={copy.footerLinkLabel}
    >
      {complete ? (
        <div className="space-y-3">
          <p role="status" className="text-sm text-muted">Check your spam folder if the email takes a few minutes to arrive.</p>
          {mode === "signup" && <Link href="/signup?resend=1" className="text-sm font-semibold text-navy underline">Send another verification email</Link>}
        </div>
      ) : (
        <form method="post" onSubmit={submit} noValidate className="space-y-4">
          {mode === "signup" && (
            <Input label="Full name" name="fullName" autoComplete="name" placeholder="Jordan Patel" maxLength={100} error={errors.name} required />
          )}
          <Input label="Email address" type="email" name="email" autoComplete="email" placeholder="you@example.com" maxLength={254} error={errors.email} required />
          {(mode === "login" || mode === "signup") && (
            <PasswordInput
              label="Password"
              name="password"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              placeholder={mode === "login" ? "Enter your password" : "At least 8 characters"}
              hint={mode === "signup" ? "Use at least 8 characters." : undefined}
              error={errors.password}
              required
            />
          )}
          {mode === "login" && (
            <p className="text-right text-sm">
              <Link href="/forgot-password" className="font-medium text-navy hover:underline">Forgot password?</Link>
            </p>
          )}
          {notice && <ErrorState title="Couldn’t continue" description={notice} />}
          <Button type="submit" size="lg" loading={pending} className="w-full">{copy.action}</Button>
        </form>
      )}
    </AuthShell>
  );
}
