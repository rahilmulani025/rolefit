import { cache } from "react";
import { ApiError } from "@/lib/api-client";
import { requireWorkspaceUser } from "@/lib/auth/server";
import { getProfile, type Profile } from "@/services/profile";

type ProfileResult = { profile: Profile; error: null } | { profile: null; error: string };

export const loadWorkspaceProfile = cache(async (): Promise<ProfileResult> => {
  const { client } = await requireWorkspaceUser();
  try {
    // The layout verifies the user. Only use getSession() to forward the bearer token.
    const { data } = await client.auth.getSession();
    const profile = await getProfile(data.session?.access_token ?? "");
    return { profile, error: null };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return { profile: null, error: "Your session could not be verified. Sign in again." };
    }
    return { profile: null, error: "Profile storage could not be reached. Try again in a moment." };
  }
});
