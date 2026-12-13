export type Decoder<T> = (value: unknown) => T;

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly detail?: string;

  constructor(status: number, code?: string, detail?: string) {
    super(detail || `API request failed with status ${status}`);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

export function getApiBaseUrl(): URL {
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
  url.pathname = url.pathname === "/" ? "/api/v1/" : url.pathname.replace(/\/*$/, "/");
  return url;
}

export async function apiGet<T>(
  endpoint: string,
  decode: Decoder<T>,
  signal: AbortSignal,
): Promise<T> {
  return apiRequest(endpoint, decode, { signal });
}

async function parseErrorBody(response: Response): Promise<{ code?: string; message?: string }> {
  try {
    const body: unknown = await response.json();
    if (
      typeof body === "object" &&
      body !== null &&
      "error" in body &&
      typeof body.error === "object" &&
      body.error !== null
    ) {
      const err = body.error as { code?: unknown; message?: unknown };
      return {
        code: typeof err.code === "string" ? err.code : undefined,
        message: typeof err.message === "string" ? err.message : undefined,
      };
    }
  } catch {
    // Ignore non-JSON error responses.
  }
  return {};
}

export async function apiRequest<T>(
  endpoint: string,
  decode: Decoder<T>,
  options: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    accessToken?: string;
    json?: object;
    formData?: FormData;
    timeoutMs?: number;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const base = getApiBaseUrl();
  const url = new URL(endpoint, base);
  if (url.origin !== base.origin || !url.pathname.startsWith(base.pathname)) {
    throw new Error("Invalid API path");
  }
  if (
    options.accessToken &&
    url.protocol !== "https:" &&
    !["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
  ) {
    throw new Error("Authenticated API requests require HTTPS");
  }
  const headers = new Headers({ Accept: "application/json" });
  if (options.accessToken) headers.set("Authorization", `Bearer ${options.accessToken}`);
  if (options.json) headers.set("Content-Type", "application/json");

  const method = options.method ?? (options.json ? "PATCH" : options.formData ? "POST" : "GET");
  const body = options.formData
    ? options.formData
    : options.json
      ? JSON.stringify(options.json)
      : undefined;

  const timeout = AbortSignal.timeout(options.timeoutMs ?? (options.formData ? 30_000 : 15_000));
  const response = await fetch(url, {
    headers,
    method,
    body,
    cache: "no-store",
    redirect: "error",
    signal: options.signal ? AbortSignal.any([options.signal, timeout]) : timeout,
  });
  if (!response.ok) {
    const parsed = await parseErrorBody(response);
    throw new ApiError(response.status, parsed.code, parsed.message);
  }
  if (response.status === 204 || response.status === 205) {
    return decode(undefined);
  }
  const responseBody: unknown = await response.json();
  return decode(responseBody);
}
