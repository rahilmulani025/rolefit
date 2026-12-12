import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { ApiError } from "@/lib/api-client";
import { formatOptimizationError } from "@/services/optimizations";

describe("optimizations service helpers", () => {
  it("formats ApiError detail cleanly", () => {
    const err = new ApiError(409, "optimization_revision_conflict", "Revision conflict.");
    assert.equal(formatOptimizationError(err), "Revision conflict.");
  });

  it("formats unknown errors safely", () => {
    assert.equal(
      formatOptimizationError("unexpected"),
      "An unexpected optimization error occurred.",
    );
  });
});
