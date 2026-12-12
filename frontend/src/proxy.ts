import { createServerClient } from "@supabase/ssr";
import { type NextRequest, NextResponse } from "next/server";
import { authConfig, authFetch } from "@/lib/auth/config";
import { safeWorkspaceRedirect } from "@/lib/auth/redirect";

export async function proxy(request: NextRequest) {
  const config = authConfig();
  let response = NextResponse.next({ request });
  let authenticated = false;

  if (config) {
    const client = createServerClient(config.url, config.key, {
      global: { fetch: authFetch },
      cookieOptions: { secure: request.nextUrl.protocol === "https:", sameSite: "lax" },
      cookies: {
        getAll: () => request.cookies.getAll(),
        setAll: (values, headers) => {
          values.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          values.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
          Object.entries(headers ?? {}).forEach(([name, value]) => response.headers.set(name, value));
        },
      },
    });
    try {
      const { data, error } = await client.auth.getClaims();
      authenticated = !error && data?.claims.role === "authenticated" && !!data.claims.sub;
    } catch {
      authenticated = false;
    }
  }

  if (!authenticated) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    url.searchParams.set("next", safeWorkspaceRedirect(request.nextUrl.pathname + request.nextUrl.search));
    const redirect = NextResponse.redirect(url);
    response.cookies.getAll().forEach((cookie) => redirect.cookies.set(cookie));
    response = redirect;
  }
  response.headers.set("Cache-Control", "private, no-store");
  return response;
}

export const config = {
  matcher: [
    "/dashboard/:path*", "/resumes/:path*", "/analysis/:path*", "/builder/:path*",
    "/interviews/:path*", "/performance/:path*", "/settings/:path*",
  ],
};
