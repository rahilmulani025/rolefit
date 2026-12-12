"use client";

import { ApiError } from "@/lib/api-client";
import { browserAuth } from "@/lib/auth/browser";

export async function getClientAccessToken(): Promise<string> {
  const { data, error } = await browserAuth().auth.getSession();
  const token = data.session?.access_token;
  if (error || !token) {
    throw new ApiError(401, "unauthorized", "Your session expired. Sign in again to continue.");
  }
  return token;
}
