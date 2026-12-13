import assert from "node:assert/strict";
import test from "node:test";
import { authConfigurationMessage, authRedirect } from "@/lib/auth/config";

test("email redirects reject a concatenated site URL and use a valid production origin", (t) => {
  const previousSiteUrl = process.env.NEXT_PUBLIC_SITE_URL;
  t.after(() => {
    if (previousSiteUrl === undefined) delete process.env.NEXT_PUBLIC_SITE_URL;
    else process.env.NEXT_PUBLIC_SITE_URL = previousSiteUrl;
  });

  const productionOrigin = "https://rolefit.example";
  process.env.NEXT_PUBLIC_SITE_URL = `http://localhost:3000${productionOrigin}`;

  assert.throws(() => authRedirect("/auth/confirm"), { message: authConfigurationMessage });
  assert.throws(() => authRedirect("/reset-password"), { message: authConfigurationMessage });

  process.env.NEXT_PUBLIC_SITE_URL = productionOrigin;

  assert.equal(authRedirect("/auth/confirm"), `${productionOrigin}/auth/confirm`);
  assert.equal(authRedirect("/reset-password"), `${productionOrigin}/reset-password`);
});
