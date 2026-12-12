import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import { authConfig, authFetch } from "@/lib/auth/config";

export async function serverAuth(writable = false) {
  const config = authConfig();
  if (!config) return null;
  const cookieStore = await cookies();

  return createServerClient(config.url, config.key, {
    global: { fetch: authFetch },
    cookieOptions: {
      secure: process.env.NEXT_PUBLIC_SITE_URL?.startsWith("https://") ?? false,
      sameSite: "lax",
    },
    cookies: {
      getAll: () => cookieStore.getAll(),
      setAll: (values) => {
        if (writable) {
          values.forEach(({ name, value, options }) => cookieStore.set(name, value, options));
        }
      },
    },
  });
}

export const requireWorkspaceUser = cache(async () => {
  const client = await serverAuth();
  const user = await client?.auth.getUser()
    .then(({ data }) => data.user)
    .catch(() => null);
  if (!client || !user?.email || !user.email_confirmed_at) redirect("/login");
  return { client, user };
});
