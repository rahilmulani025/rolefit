const missingConfig = "Authentication is not configured in this environment.";

function origin(value: string | undefined): URL | null {
  try {
    const url = new URL(value ?? "");
    const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    if (url.username || url.password || url.pathname !== "/" || url.search || url.hash) return null;
    if (url.protocol === "https:" || (url.protocol === "http:" && local)) return url;
  } catch {
    return null;
  }
  return null;
}

export function authConfig() {
  const url = origin(process.env.NEXT_PUBLIC_SUPABASE_URL?.trim());
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY?.trim();
  return url && key?.startsWith("sb_publishable_") ? { url: url.origin, key } : null;
}

export function authRedirect(path: "/auth/confirm" | "/reset-password"): string {
  const site = origin(
    process.env.NEXT_PUBLIC_SITE_URL?.trim() ||
      (process.env.NODE_ENV === "development" ? "http://localhost:3000" : undefined),
  );
  if (!site) throw new Error(missingConfig);
  return new URL(path, site).href;
}

export const authConfigurationMessage = missingConfig;

export const authFetch: typeof fetch = (input, init) => {
  const timeout = AbortSignal.timeout(10000);
  const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  return fetch(input, { ...init, cache: "no-store", signal });
};
