export type Decoder<T> = (value: unknown) => T;

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`API request failed with status ${status}`);
  }
}

function getApiBaseUrl(): URL {
  const configuredUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!configuredUrl) {
    throw new Error("Missing NEXT_PUBLIC_API_BASE_URL");
  }

  const url = new URL(configuredUrl);
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash
  ) {
    throw new Error("Invalid NEXT_PUBLIC_API_BASE_URL");
  }
  url.pathname = url.pathname.replace(/\/*$/, "/");
  return url;
}

export async function apiGet<T>(
  endpoint: string,
  decode: Decoder<T>,
  signal: AbortSignal,
): Promise<T> {
  return apiRequest(endpoint, decode, { signal });
}

export async function apiRequest<T>(
  endpoint: string,
  decode: Decoder<T>,
  options: { accessToken?: string; json?: object; signal?: AbortSignal } = {},
): Promise<T> {
  const base = getApiBaseUrl();
  const url = new URL(endpoint, base);
  if (url.origin !== base.origin || !url.pathname.startsWith(base.pathname)) {
    throw new Error("Invalid API path");
  }
  if (options.accessToken && url.protocol !== "https:" &&
    !["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)) {
    throw new Error("Authenticated API requests require HTTPS");
  }
  const headers = new Headers({ Accept: "application/json" });
  if (options.accessToken) headers.set("Authorization", `Bearer ${options.accessToken}`);
  if (options.json) headers.set("Content-Type", "application/json");

  const timeout = AbortSignal.timeout(8000);
  const response = await fetch(url, {
    headers,
    method: options.json ? "PATCH" : "GET",
    body: options.json ? JSON.stringify(options.json) : undefined,
    cache: "no-store",
    redirect: "error",
    signal: options.signal ? AbortSignal.any([options.signal, timeout]) : timeout,
  });
  if (!response.ok) {
    throw new ApiError(response.status);
  }
  const body: unknown = await response.json();
  return decode(body);
}
