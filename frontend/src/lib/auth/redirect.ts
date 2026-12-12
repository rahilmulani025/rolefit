const workspacePaths = ["/dashboard", "/resumes", "/analysis", "/builder", "/interviews", "/performance", "/settings"];

export function safeWorkspaceRedirect(value: unknown): string {
  if (
    typeof value !== "string" || !value.startsWith("/") || value.startsWith("//") ||
    value.includes("\\") || Array.from(value).some((char) => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)
  ) {
    return "/dashboard";
  }
  const base = "https://rolefit.invalid";
  try {
    const url = new URL(value, base);
    if (url.origin === base && workspacePaths.some((path) =>
      url.pathname === path || url.pathname.startsWith(path + "/")
    )) {
      return url.pathname + url.search;
    }
  } catch {
    return "/dashboard";
  }
  return "/dashboard";
}
