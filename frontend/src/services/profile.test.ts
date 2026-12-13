import assert from "node:assert/strict";
import test from "node:test";
import { getProfile, saveProfile } from "@/services/profile";

test("reads and saves profiles under API v1 for both origin-only and versioned base URLs", async (t) => {
  const previousBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
  t.after(() => {
    if (previousBaseUrl === undefined) delete process.env.NEXT_PUBLIC_API_BASE_URL;
    else process.env.NEXT_PUBLIC_API_BASE_URL = previousBaseUrl;
  });

  const origin = "https://api.rolefit.example";
  const changes = { full_name: "RoleFit Test", career_stage: "student" } as const;
  const profile = { ...changes, id: "test-profile", created_at: "2026-12-13", updated_at: "2026-12-13" };
  const requests: string[] = [];
  t.mock.method(globalThis, "fetch", async (input: URL, init: RequestInit) => {
    assert.equal(String(input), `${origin}/api/v1/profile`);
    assert.equal(new Headers(init.headers).get("Authorization"), "Bearer synthetic-token");
    if (init.method === "PATCH") assert.equal(init.body, JSON.stringify(changes));
    requests.push(init.method ?? "GET");
    return Response.json(profile);
  });

  for (const base of [origin, `${origin}/api/v1`]) {
    process.env.NEXT_PUBLIC_API_BASE_URL = base;
    assert.deepEqual(await getProfile("synthetic-token"), profile);
    assert.deepEqual(await saveProfile("synthetic-token", changes), profile);
  }

  assert.deepEqual(requests, ["GET", "PATCH", "GET", "PATCH"]);
});
