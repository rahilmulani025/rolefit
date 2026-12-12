"use server";

import { createClient } from "@supabase/supabase-js";
import { authConfig, authConfigurationMessage, authFetch } from "@/lib/auth/config";
import { authMessage, passwordError } from "@/lib/auth/form";
import { serverAuth } from "@/lib/auth/server";

export type EmailActionResult = { ok: true } | { ok: false; message: string; expired?: boolean };

const unavailable = { ok: false, message: "Authentication is temporarily unavailable. Try again." } as const;
const unconfigured = { ok: false, message: authConfigurationMessage } as const;
const expired = { ok: false, message: "This email link is invalid or has expired. Request a new link.", expired: true } as const;

function validHash(hash: string): boolean {
  return typeof hash === "string" && /^[A-Za-z0-9_-]{20,256}$/.test(hash);
}

export async function confirmEmail(hash: string): Promise<EmailActionResult> {
  if (!validHash(hash)) return expired;
  const client = await serverAuth(true);
  if (!client) return unconfigured;
  try {
    const { data, error } = await client.auth.verifyOtp({ type: "email", token_hash: hash });
    if (error && (!error.status || error.status >= 500)) return unavailable;
    return !error && data.session ? { ok: true } : expired;
  } catch {
    return unavailable;
  }
}

export async function setRecoveredPassword(
  hash: string, password: string, confirmation: string,
): Promise<EmailActionResult> {
  if (!validHash(hash)) return expired;
  if (typeof password !== "string" || typeof confirmation !== "string") {
    return { ok: false, message: "Enter and confirm your new password." };
  }
  const invalid = passwordError(password);
  if (invalid || password !== confirmation) {
    return { ok: false, message: invalid ?? "The passwords do not match." };
  }
  const config = authConfig();
  if (!config) return unconfigured;

  // Keep the short-lived recovery session on the server, separate from workspace cookies.
  const client = createClient(config.url, config.key, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
    global: { fetch: authFetch },
  });
  try {
    const { error: verificationError, data } = await client.auth.verifyOtp({
      type: "recovery", token_hash: hash,
    });
    if (verificationError && (!verificationError.status || verificationError.status >= 500)) return unavailable;
    if (verificationError || !data.session) return expired;

    const { error } = await client.auth.updateUser({ password });
    if (error) {
      await client.auth.signOut({ scope: "local" }).catch(() => {});
      return {
        ok: false,
        expired: true,
        message: authMessage(error, "The password could not be changed.") + " Request a new recovery link to retry.",
      };
    }
    await client.auth.signOut({ scope: "global" }).catch(() => {});
    return { ok: true };
  } catch {
    return unavailable;
  }
}
