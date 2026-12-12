"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, useTransition, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/api-client";
import { browserAuth } from "@/lib/auth/browser";
import { careerStages, isCareerStage, saveProfile, type Profile } from "@/services/profile";

const choices = [{ value: "unspecified", label: "Prefer not to say" }, ...careerStages];

export function RetryProfile() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return <Button variant="outline" size="sm" loading={pending} onClick={() => startTransition(() => router.refresh())}>Reload settings</Button>;
}

export function ProfileSettings({ email, profile }: { email: string; profile: Profile }) {
  const router = useRouter();
  const [fullName, setFullName] = useState(profile.full_name ?? "");
  const [careerStage, setCareerStage] = useState<string>(profile.career_stage ?? "unspecified");
  const [nameError, setNameError] = useState<string>();
  const [error, setError] = useState<string>();
  const [sessionExpired, setSessionExpired] = useState(false);
  const [pending, setPending] = useState(false);
  const [saved, setSaved] = useState(false);
  const inFlight = useRef(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    setError(undefined);
    setSessionExpired(false);
    setSaved(false);
    const name = fullName.trim();
    if (name.length < 2 || name.length > 100) {
      setNameError("Enter a name with 2 to 100 characters.");
      return;
    }
    setNameError(undefined);
    setPending(true);
    inFlight.current = true;
    try {
      const { data, error: sessionError } = await browserAuth().auth.getSession();
      if (sessionError) throw sessionError;
      const updated = await saveProfile(data.session?.access_token ?? "", {
        full_name: name,
        career_stage: isCareerStage(careerStage) ? careerStage : null,
      });
      setFullName(updated.full_name ?? "");
      setCareerStage(updated.career_stage ?? "unspecified");
      setSaved(true);
      router.refresh();
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        setSessionExpired(true);
        setError("Your session has expired. Sign in again to save your changes.");
      } else {
        setError("Your profile could not be saved. Check your connection and try again.");
      }
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle>Profile</CardTitle></CardHeader>
      <CardContent>
        <form method="post" onSubmit={submit} noValidate className="space-y-4">
          <Input label="Full name" autoComplete="name" value={fullName} maxLength={100} disabled={pending} onChange={(event) => { setFullName(event.target.value); setSaved(false); }} error={nameError} required />
          <Input label="Account email" type="email" value={email} readOnly />
          <Select label="Career stage" hint="Optional" value={careerStage} onValueChange={(value) => { setCareerStage(value); setSaved(false); }} options={choices} disabled={pending} />
          {error && (
            <ErrorState title="Couldn’t save changes" description={error} action={sessionExpired && (
              <Link className="text-sm font-semibold underline" href="/login?next=%2Fsettings">Sign in</Link>
            )} />
          )}
          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" loading={pending}>Save changes</Button>
            {saved && <p role="status" className="text-sm font-medium text-success">Profile updated.</p>}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
