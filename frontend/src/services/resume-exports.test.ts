import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { ApiError } from "@/lib/api-client";
import {
  defaultFormattingFromTemplate,
  formatBuilderError,
  type TemplateMetadata,
} from "@/services/resume-exports";

describe("resume-exports service helpers", () => {
  it("builds default formatting from template metadata", () => {
    const meta: TemplateMetadata = {
      template_id: "classic",
      template_name: "RoleFit Classic",
      template_version: "1.0",
      description: "Classic",
      recommended_use: "General",
      supported_page_sizes: ["a4", "letter"],
      supported_font_families: ["times", "helvetica"],
      default_font_size: 10.5,
      default_heading_size: 12.5,
      default_accent_color: "#0B2545",
      default_margins: { top: 44, bottom: 44, left: 48, right: 48 },
      default_section_spacing: 10,
      default_line_spacing: 1.2,
      recommended_section_order: ["professional_summary", "education"],
      supported_customizations: ["page_size"],
    };
    const fmt = defaultFormattingFromTemplate(meta);
    assert.equal(fmt.page_size, "a4");
    assert.equal(fmt.font_family, "times");
    assert.equal(fmt.accent_color, "#0B2545");
  });

  it("formats ApiError cleanly", () => {
    const err = new ApiError(409, "design_revision_conflict", "Design modified elsewhere.");
    assert.equal(formatBuilderError(err), "Design modified elsewhere.");
  });
});
