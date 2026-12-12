"use client";

import { createBrowserClient } from "@supabase/ssr";
import { authConfig, authConfigurationMessage, authFetch } from "@/lib/auth/config";

export function browserAuth() {
  const config = authConfig();
  if (!config) throw new Error(authConfigurationMessage);
  return createBrowserClient(config.url, config.key, {
    global: { fetch: authFetch },
    cookieOptions: { secure: window.location.protocol === "https:", sameSite: "lax" },
  });
}
