"use client";

import { AlertTriangle, ChevronDown, ChevronRight, FileText, Info } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import type { DetectedSection, ResumeExtraction, SectionType } from "@/services/resumes";

const SECTION_LABELS: Record<SectionType, string> = {
  contact_information: "Contact information",
  professional_summary: "Professional summary",
  career_objective: "Career objective",
  technical_skills: "Technical skills",
  soft_skills: "Soft skills",
  education: "Education",
  work_experience: "Work experience",
  internships: "Internships",
  projects: "Projects",
  certifications: "Certifications",
  achievements: "Achievements",
  publications: "Publications",
  languages: "Languages",
  interests: "Interests",
  additional_information: "Additional information",
  unclassified: "Unclassified content",
};

function formatSourceRef(section: DetectedSection): string | null {
  const parts: string[] = [];
  if (section.page_start !== null) {
    parts.push(
      section.page_end !== null && section.page_end !== section.page_start
        ? `Pages ${section.page_start}–${section.page_end}`
        : `Page ${section.page_start}`,
    );
  }
  if (section.paragraph_start !== null) {
    parts.push(
      section.paragraph_end !== null && section.paragraph_end !== section.paragraph_start
        ? `Paragraphs ${section.paragraph_start + 1}–${section.paragraph_end + 1}`
        : `Paragraph ${section.paragraph_start + 1}`,
    );
  }
  return parts.length > 0 ? parts.join(" · ") : null;
}

export function ResumeExtractionViewer({ extraction }: { extraction: ResumeExtraction }) {
  const [textMode, setTextMode] = useState<"normalized" | "raw">("normalized");
  const [collapsed, setCollapsed] = useState<Record<number, boolean>>({});

  const sections = extraction.detected_sections;
  const meta = extraction.document_metadata;
  const displayedText = textMode === "normalized" ? extraction.normalized_text : extraction.raw_text;

  function toggleSection(index: number) {
    setCollapsed((prev) => ({ ...prev, [index]: !prev[index] }));
  }

  function setAllSections(isCollapsed: boolean) {
    const next: Record<number, boolean> = {};
    sections.forEach((_, idx) => {
      next[idx] = isCollapsed;
    });
    setCollapsed(next);
  }

  return (
    <div id="extraction" className="space-y-6">
      {/* Actionable parser warnings */}
      {meta.is_image_only && (
        <ErrorState
          tone="warning"
          title="Scanned or image-only PDF detected"
          description="No selectable text could be extracted from this PDF. The current version of RoleFit does not support OCR. Upload a text-based PDF or DOCX resume to use it in job analysis."
        />
      )}

      {extraction.warnings.length > 0 && (
        <Card className="border-warning/30 bg-warning-soft/30">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-sm text-ink">
              <AlertTriangle className="size-4 text-warning" aria-hidden="true" />
              <span>Parser warnings ({extraction.warnings.length})</span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-xs leading-relaxed text-ink">
              {extraction.warnings.map((w, idx) => (
                <li key={`${w.code}-${idx}`} className="flex flex-wrap items-baseline gap-2">
                  <Badge tone="warning">{w.code}</Badge>
                  <span>{w.message}</span>
                  {w.page !== null && <span className="text-muted">(Page {w.page})</span>}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* Extraction metadata */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Extraction summary</CardTitle>
          <CardDescription>
            Method: {extraction.extraction_method === "pymupdf" ? "PyMuPDF (PDF)" : "python-docx (DOCX)"}{" "}
            · Parser {extraction.parser_version}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {meta.page_count !== null && (
              <div>
                <dt className="text-xs text-muted">Pages</dt>
                <dd className="mt-0.5 text-base font-semibold text-navy">{meta.page_count}</dd>
              </div>
            )}
            {meta.paragraph_count !== null && (
              <div>
                <dt className="text-xs text-muted">Paragraphs</dt>
                <dd className="mt-0.5 text-base font-semibold text-navy">{meta.paragraph_count}</dd>
              </div>
            )}
            {meta.table_count !== null && (
              <div>
                <dt className="text-xs text-muted">Tables</dt>
                <dd className="mt-0.5 text-base font-semibold text-navy">{meta.table_count}</dd>
              </div>
            )}
            <div>
              <dt className="text-xs text-muted">Words extracted</dt>
              <dd className="mt-0.5 text-base font-semibold text-navy">
                {meta.word_count.toLocaleString()}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted">Detected sections</dt>
              <dd className="mt-0.5 text-base font-semibold text-navy">{sections.length}</dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      {/* Detected Sections */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Detected resume sections</CardTitle>
              <CardDescription>
                Deterministic rule-based grouping of extracted content. Only sections found in
                your document are shown.
              </CardDescription>
            </div>
            {sections.length > 1 && (
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="sm" onClick={() => setAllSections(false)}>
                  Expand all
                </Button>
                <Button variant="ghost" size="sm" onClick={() => setAllSections(true)}>
                  Collapse all
                </Button>
              </div>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {sections.length === 0 ? (
            <p className="text-sm text-muted">
              No text sections could be extracted from this document.
            </p>
          ) : (
            sections.map((section, index) => {
              const isCollapsed = Boolean(collapsed[index]);
              const sourceRef = formatSourceRef(section);
              const label = SECTION_LABELS[section.section_type] ?? section.section_type;

              return (
                <div
                  key={`${section.section_type}-${index}`}
                  className="overflow-hidden rounded-lg border border-line bg-canvas/50"
                >
                  <button
                    type="button"
                    aria-expanded={!isCollapsed}
                    onClick={() => toggleSection(index)}
                    className="flex w-full cursor-pointer items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-surface-subtle/70"
                  >
                    <div className="flex min-w-0 flex-wrap items-center gap-2">
                      {isCollapsed ? (
                        <ChevronRight className="size-4 shrink-0 text-muted" aria-hidden="true" />
                      ) : (
                        <ChevronDown className="size-4 shrink-0 text-muted" aria-hidden="true" />
                      )}
                      <span className="text-sm font-semibold text-navy">{label}</span>
                      {section.heading &&
                        section.heading.toLowerCase() !== label.toLowerCase() && (
                          <span className="truncate text-xs text-muted">({section.heading})</span>
                        )}
                      {section.section_type === "unclassified" && (
                        <Badge tone="warning">Unclassified</Badge>
                      )}
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      {sourceRef && <Badge tone="neutral">{sourceRef}</Badge>}
                    </div>
                  </button>

                  {!isCollapsed && (
                    <div className="border-t border-line bg-surface px-4 py-3">
                      <pre className="font-sans text-sm leading-relaxed whitespace-pre-wrap break-words text-ink">
                        {section.content}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </CardContent>
      </Card>

      {/* Extracted Plain Text Preview */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <FileText className="size-4 text-teal" aria-hidden="true" />
                <span>Extracted text preview</span>
              </CardTitle>
              <CardDescription>
                Plain-text output from the parser—this is not a visual reproduction of your original
                document layout.
              </CardDescription>
            </div>
            <div className="inline-flex rounded-lg border border-line bg-canvas p-0.5">
              <button
                type="button"
                aria-pressed={textMode === "normalized"}
                onClick={() => setTextMode("normalized")}
                className={`cursor-pointer rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  textMode === "normalized"
                    ? "bg-navy text-white"
                    : "text-muted hover:text-navy"
                }`}
              >
                Normalized text
              </button>
              <button
                type="button"
                aria-pressed={textMode === "raw"}
                onClick={() => setTextMode("raw")}
                className={`cursor-pointer rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  textMode === "raw"
                    ? "bg-navy text-white"
                    : "text-muted hover:text-navy"
                }`}
              >
                Raw text
              </button>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="mb-3 flex items-start gap-2 rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
            <Info className="mt-0.5 size-3.5 shrink-0 text-teal" aria-hidden="true" />
            <span>
              Rendered as untrusted plain text. Technical tokens (such as C++, C#, .NET, Node.js)
              are preserved without rewriting.
            </span>
          </div>
          {displayedText.trim() ? (
            <pre className="max-h-[28rem] overflow-y-auto rounded-lg border border-line bg-canvas p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap break-words text-ink">
              {displayedText}
            </pre>
          ) : (
            <p className="rounded-lg border border-dashed border-line p-6 text-center text-sm text-muted">
              No plain text was extracted from this document.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
