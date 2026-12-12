import type { AuthError } from "@supabase/supabase-js";
import { authConfigurationMessage } from "@/lib/auth/config";

export const emailValid = (email: string) =>
  email.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

export function passwordError(password: string): string | undefined {
  if (password.length < 8) return "Use at least 8 characters.";
  if (new TextEncoder().encode(password).length > 72) return "Use a shorter password.";
}

export function authMessage(error: AuthError, fallback: string): string {
  switch (error.code) {
    case "invalid_credentials": return "The email address or password is incorrect.";
    case "email_not_confirmed": return "Verify your email using the link in your inbox.";
    case "weak_password": return "Choose a stronger password and try again.";
    case "same_password": return "Choose a password different from your current password.";
    case "over_email_send_rate_limit":
    case "over_request_rate_limit": return "Please wait a moment and try again.";
    default:
      return !error.status || error.status >= 500 ? "Authentication is temporarily unavailable. Try again." : fallback;
  }
}

export function unexpectedAuthMessage(error: unknown): string {
  return error instanceof Error && error.message === authConfigurationMessage
    ? authConfigurationMessage
    : "Authentication is temporarily unavailable. Check your connection and try again.";
}
