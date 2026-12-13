import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { ApiError } from "@/lib/api-client";
import { formatEvaluationError, formatScoreOrUnavailable } from "@/services/evaluations";

describe("evaluations service helpers", () => {
  it("formats null scores as Unavailable", () => {
    assert.equal(formatScoreOrUnavailable(null), "Unavailable");
    assert.equal(formatScoreOrUnavailable(undefined), "Unavailable");
    assert.equal(formatScoreOrUnavailable(82.45), "82.5%");
  });

  it("formats ApiError detail cleanly", () => {
    const err = new ApiError(400, "external_ai_consent_required", "Consent required.");
    assert.equal(formatEvaluationError(err), "Consent required.");
  });
});
