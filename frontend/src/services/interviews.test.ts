import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { ApiError } from "@/lib/api-client";
import { formatDurationSeconds, formatInterviewError } from "@/services/interviews";

describe("interviews service helpers", () => {
  it("formats duration seconds cleanly", () => {
    assert.equal(formatDurationSeconds(45), "45s");
    assert.equal(formatDurationSeconds(125), "2m 5s");
  });

  it("formats ApiError detail cleanly", () => {
    const err = new ApiError(409, "answer_revision_conflict", "Answer modified.");
    assert.equal(formatInterviewError(err), "Answer modified.");
  });
});
