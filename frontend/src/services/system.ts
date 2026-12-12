import { apiGet } from "@/lib/api-client";
import type { HealthResponse } from "@/types/api";

export function getHealth(signal: AbortSignal): Promise<HealthResponse> {
  return apiGet("health", (body) => {
    if (typeof body === "object" && body !== null && "status" in body && body.status === "ok") {
      return { status: "ok" };
    }
    throw new Error("Unexpected health response");
  }, signal);
}
