"use client";

import {
  AlertTriangle,
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Info,
  Layers,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Sliders,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  getResumeVersion,
  type ResumeDocumentData,
  type ResumeVersion,
} from "@/services/optimizations";
import {
  cloneVersionFromBuilder,
  defaultFormattingFromTemplate,
  exportResumeBinary,
  fetchPreviewPdfBlob,
  formatBuilderError,
  getResumeDesign,
  listResumeTemplates,
  listVersionExports,
  updateResumeDesign,
  type FontFamily,
  type FormattingSettings,
  type OutputFormat,
  type PageSize,
  type ReadabilityReport,
  type ResumeDesign,
  type ResumeExportMetadata,
  type TemplateId,
  type TemplateMetadata,
} from "@/services/resume-exports";

type EditorTab = "design" | "content" | "readability";
type PreviewMode = "structured" | "pdf";

const SECTION_LABELS: Record<string, string> = {
  professional_summary: "Professional Summary",
  technical_skills: "Technical Skills",
  work_experience: "Work Experience",
  internships: "Internships",
  projects: "Projects",
  education: "Education",
  certifications: "Certifications",
  achievements: "Achievements",
  publications: "Publications",
  languages: "Languages",
  soft_skills: "Soft Skills",
  additional_sections: "Additional Sections",
};

const ACCENT_PRESETS = ["#0B2545", "#009B8E", "#1E3A8A", "#16805D", "#172033"];

function TemplateThumbnail({
  templateId,
  accent,
}: {
  templateId: TemplateId;
  accent: string;
}) {
  const isSerif = templateId === "classic";
  const isGrad = templateId === "graduate";
  return (
    <div
      className="h-24 w-full rounded border border-line bg-white p-2.5 text-[7px] leading-tight text-ink shadow-xs"
      style={{ fontFamily: isSerif ? "Georgia, serif" : "sans-serif" }}
    >
      <div className="font-bold" style={{ color: templateId === "classic" ? "#172033" : accent }}>
        Alex Candidate
      </div>
      <div className="mt-0.5 text-[6px] text-muted">alex@example.com · github.com/alex</div>
      <div className="my-1 h-px w-full" style={{ backgroundColor: accent }} />
      {isGrad ? (
        <>
          <div className="font-bold uppercase" style={{ color: accent }}>
            Education
          </div>
          <div className="text-[6px] text-muted">B.S. Computer Science · 2021–2025</div>
          <div className="mt-1 font-bold uppercase" style={{ color: accent }}>
            Projects
          </div>
          <div className="text-[6px] text-muted">• Distributed API Service</div>
        </>
      ) : (
        <>
          <div className="font-bold uppercase" style={{ color: accent }}>
            Summary
          </div>
          <div className="text-[6px] text-muted">Backend engineer building reliable APIs.</div>
          <div className="mt-1 font-bold uppercase" style={{ color: accent }}>
            Experience
          </div>
          <div className="text-[6px] text-muted">• Software Engineer · Acme Labs</div>
        </>
      )}
    </div>
  );
}

function FastStructuredPreview({
  doc,
  formatting,
  sectionOrder,
  templateId,
}: {
  doc: ResumeDocumentData;
  formatting: FormattingSettings;
  sectionOrder: string[];
  templateId: TemplateId;
}) {
  const hidden = new Set(formatting.hidden_sections);
  const accent = formatting.accent_color;
  const isSerif = formatting.font_family === "times" || formatting.font_family === "georgia";

  const renderSection = (secId: string) => {
    if (hidden.has(secId)) return null;
    if (secId === "professional_summary" && doc.professional_summary) {
      return (
        <div key={secId} className="space-y-1">
          <h4 className="border-b border-line pb-0.5 text-xs font-bold uppercase" style={{ color: accent }}>
            Professional Summary
          </h4>
          <p className="text-xs leading-relaxed text-ink">{doc.professional_summary}</p>
        </div>
      );
    }
    if (secId === "technical_skills" && doc.technical_skills.length > 0) {
      return (
        <div key={secId} className="space-y-1">
          <h4 className="border-b border-line pb-0.5 text-xs font-bold uppercase" style={{ color: accent }}>
            Technical Skills
          </h4>
          <p className="text-xs text-ink">{doc.technical_skills.map((s) => s.name).join(", ")}</p>
        </div>
      );
    }
    if (secId === "work_experience" && doc.work_experience.length > 0) {
      return (
        <div key={secId} className="space-y-2">
          <h4 className="border-b border-line pb-0.5 text-xs font-bold uppercase" style={{ color: accent }}>
            Work Experience
          </h4>
          {doc.work_experience.map((exp) => (
            <div key={exp.id} className="space-y-0.5 text-xs">
              <p className="font-semibold text-ink">
                {exp.job_title} — {exp.organization}
              </p>
              {(exp.start_date || exp.end_date) && (
                <p className="text-[11px] text-muted">
                  {[exp.start_date, exp.end_date].filter(Boolean).join(" – ")}
                </p>
              )}
              {exp.description && <p className="text-ink">{exp.description}</p>}
              {exp.responsibilities.length > 0 && (
                <ul className="list-disc space-y-0.5 pl-4 text-ink">
                  {exp.responsibilities.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      );
    }
    if (secId === "projects" && doc.projects.length > 0) {
      return (
        <div key={secId} className="space-y-2">
          <h4 className="border-b border-line pb-0.5 text-xs font-bold uppercase" style={{ color: accent }}>
            Projects
          </h4>
          {doc.projects.map((p) => (
            <div key={p.id} className="space-y-0.5 text-xs">
              <p className="font-semibold text-ink">{p.title}</p>
              {p.description && <p className="text-ink">{p.description}</p>}
              {p.responsibilities.length > 0 && (
                <ul className="list-disc space-y-0.5 pl-4 text-ink">
                  {p.responsibilities.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      );
    }
    if (secId === "education" && doc.education.length > 0) {
      return (
        <div key={secId} className="space-y-1.5">
          <h4 className="border-b border-line pb-0.5 text-xs font-bold uppercase" style={{ color: accent }}>
            Education
          </h4>
          {doc.education.map((edu) => (
            <div key={edu.id} className="text-xs">
              <p className="font-semibold text-ink">{edu.institution}</p>
              <p className="text-[11px] text-muted">
                {[edu.degree, edu.specialization, edu.start_date, edu.end_date]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
          ))}
        </div>
      );
    }
    return null;
  };

  return (
    <div
      className="rounded-lg border border-line bg-white p-6 shadow-xs"
      style={{ fontFamily: isSerif ? "Georgia, Times New Roman, serif" : "inherit" }}
    >
      <div className="border-b-2 pb-3" style={{ borderColor: accent }}>
        <h3
          className="text-lg font-bold"
          style={{ color: templateId === "classic" ? "#172033" : accent }}
        >
          {doc.contact_information.full_name || "Candidate"}
        </h3>
        <p className="mt-0.5 text-xs text-muted">
          {[
            doc.contact_information.email,
            doc.contact_information.phone,
            doc.contact_information.location,
            ...doc.contact_information.links,
          ]
            .filter(Boolean)
            .join("  |  ") || "Add contact details in Content Editor"}
        </p>
      </div>
      <div className="mt-4 space-y-4">{sectionOrder.map(renderSection)}</div>
    </div>
  );
}

export default function BuilderVersionEditorPage() {
  const params = useParams<{ versionId: string }>();
  const router = useRouter();
  const versionId = params?.versionId ?? "";

  const [version, setVersion] = useState<ResumeVersion | null>(null);
  const [templates, setTemplates] = useState<TemplateMetadata[]>([]);
  const [design, setDesign] = useState<ResumeDesign | null>(null);
  const [exportsList, setExportsList] = useState<ResumeExportMetadata[]>([]);

  const [templateId, setTemplateId] = useState<TemplateId>("modern");
  const [formatting, setFormatting] = useState<FormattingSettings | null>(null);
  const [sectionOrder, setSectionOrder] = useState<string[]>([]);
  const [draftDoc, setDraftDoc] = useState<ResumeDocumentData | null>(null);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [editorTab, setEditorTab] = useState<EditorTab>("design");
  const [previewMode, setPreviewMode] = useState<PreviewMode>("structured");
  const [mobilePanel, setMobilePanel] = useState<"edit" | "preview">("edit");

  const [savingDesign, setSavingDesign] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState<string | null>(null);
  const pdfUrlRef = useRef<string | null>(null);

  const [exportingFormat, setExportingFormat] = useState<OutputFormat | null>(null);
  const [latestReadability, setLatestReadability] = useState<ReadabilityReport | null>(null);

  const [saveVersionOpen, setSaveVersionOpen] = useState(false);
  const [newVersionName, setNewVersionName] = useState("");
  const [savingVersion, setSavingVersion] = useState(false);
  const [newSkillText, setNewSkillText] = useState("");

  useEffect(() => {
    return () => {
      if (pdfUrlRef.current) {
        URL.revokeObjectURL(pdfUrlRef.current);
      }
    };
  }, []);

  const loadAll = useCallback(async () => {
    if (!versionId) return;
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const [verData, tmplList, designData, expData] = await Promise.all([
        getResumeVersion(token, versionId),
        listResumeTemplates(token),
        getResumeDesign(token, versionId),
        listVersionExports(token, versionId),
      ]);
      setVersion(verData);
      setTemplates(tmplList);
      setDesign(designData);
      setTemplateId(designData.template_id);
      setFormatting(designData.formatting_settings);
      setSectionOrder(designData.section_order);
      setDraftDoc(structuredClone(verData.document_data));
      setNewVersionName(`${verData.version_name} (Edited)`);
      setExportsList(expData.items);
      if (expData.items[0]?.readability_report) {
        setLatestReadability(expData.items[0].readability_report);
      }
    } catch (error) {
      setLoadError(formatBuilderError(error));
    } finally {
      setLoading(false);
    }
  }, [versionId]);

  useEffect(() => {
    if (!versionId) return;
    let cancelled = false;
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          getResumeVersion(token, versionId),
          listResumeTemplates(token),
          getResumeDesign(token, versionId),
          listVersionExports(token, versionId),
        ]),
      )
      .then(([verData, tmplList, designData, expData]) => {
        if (cancelled) return;
        setVersion(verData);
        setTemplates(tmplList);
        setDesign(designData);
        setTemplateId(designData.template_id);
        setFormatting(designData.formatting_settings);
        setSectionOrder(designData.section_order);
        setDraftDoc(structuredClone(verData.document_data));
        setNewVersionName(`${verData.version_name} (Edited)`);
        setExportsList(expData.items);
        if (expData.items[0]?.readability_report) {
          setLatestReadability(expData.items[0].readability_report);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(formatBuilderError(error));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [versionId]);

  async function handleSaveDesign() {
    if (!design || !formatting || savingDesign) return;
    setSavingDesign(true);
    setActionError(null);
    setStatusMessage(null);
    try {
      const token = await getClientAccessToken();
      const updated = await updateResumeDesign(token, versionId, {
        template_id: templateId,
        formatting_settings: formatting,
        section_order: sectionOrder,
        expected_revision: design.revision,
      });
      setDesign(updated);
      setStatusMessage("Builder template and formatting settings saved.");
    } catch (error) {
      setActionError(formatBuilderError(error));
    } finally {
      setSavingDesign(false);
    }
  }

  async function handleRefreshPdfPreview() {
    if (!formatting || !draftDoc || previewLoading) return;
    setPreviewLoading(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const blob = await fetchPreviewPdfBlob(token, versionId, {
        template_id: templateId,
        formatting_settings: formatting,
        section_order: sectionOrder,
        document_data_override: draftDoc,
      });
      if (pdfUrlRef.current) {
        URL.revokeObjectURL(pdfUrlRef.current);
      }
      const nextUrl = URL.createObjectURL(blob);
      pdfUrlRef.current = nextUrl;
      setPdfPreviewUrl(nextUrl);
      setPreviewMode("pdf");
    } catch (error) {
      setActionError(formatBuilderError(error));
    } finally {
      setPreviewLoading(false);
    }
  }

  async function handleExport(fmt: OutputFormat) {
    if (!formatting || !draftDoc || exportingFormat) return;
    setExportingFormat(fmt);
    setActionError(null);
    setStatusMessage(null);
    try {
      const token = await getClientAccessToken();
      const result = await exportResumeBinary(token, versionId, {
        output_format: fmt,
        template_id: templateId,
        formatting_settings: formatting,
        section_order: sectionOrder,
        document_data_override: draftDoc,
      });
      const url = URL.createObjectURL(result.blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = result.filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5_000);

      if (result.readabilityReport) {
        setLatestReadability(result.readabilityReport);
      }
      const expRes = await listVersionExports(token, versionId);
      setExportsList(expRes.items);
      setStatusMessage(
        `Exported ${result.filename} (${Math.max(1, Math.round(result.fileSize / 1024))} KB${result.pageCount ? `, ${result.pageCount} page(s)` : ""}).`,
      );
    } catch (error) {
      setActionError(formatBuilderError(error));
    } finally {
      setExportingFormat(null);
    }
  }

  async function handleSaveNewVersion() {
    if (!draftDoc || savingVersion || newVersionName.trim().length < 2) return;
    setSavingVersion(true);
    setActionError(null);
    try {
      const token = await getClientAccessToken();
      const created = await cloneVersionFromBuilder(token, versionId, {
        version_name: newVersionName.trim(),
        document_data: draftDoc,
      });
      setSaveVersionOpen(false);
      router.push(`/builder/${created.id}`);
    } catch (error) {
      setActionError(formatBuilderError(error));
      setSavingVersion(false);
    }
  }

  function handleSelectTemplate(nextId: TemplateId) {
    setTemplateId(nextId);
    const meta = templates.find((t) => t.template_id === nextId);
    if (meta && formatting) {
      setFormatting({
        ...formatting,
        accent_color: meta.default_accent_color,
        font_family: meta.supported_font_families[0] ?? formatting.font_family,
      });
      if (nextId === "graduate") {
        setSectionOrder(meta.recommended_section_order);
      }
    }
  }

  function handleResetTemplateDefaults() {
    const meta = templates.find((t) => t.template_id === templateId);
    if (!meta) return;
    setFormatting(defaultFormattingFromTemplate(meta));
    setSectionOrder(meta.recommended_section_order);
  }

  function moveSection(index: number, delta: -1 | 1) {
    const nextIdx = index + delta;
    if (nextIdx < 0 || nextIdx >= sectionOrder.length) return;
    const copy = [...sectionOrder];
    const [item] = copy.splice(index, 1);
    copy.splice(nextIdx, 0, item);
    setSectionOrder(copy);
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  if (loadError || !version || !formatting || !draftDoc) {
    return (
      <ErrorState
        title="Unable to open Resume Builder"
        description={loadError ?? "Saved resume version was not found."}
        action={
          <Button variant="outline" size="sm" onClick={() => void loadAll()}>
            Retry
          </Button>
        }
      />
    );
  }

  const contentModified = JSON.stringify(draftDoc) !== JSON.stringify(version.document_data);
  const designModified =
    design !== null &&
    (templateId !== design.template_id ||
      JSON.stringify(formatting) !== JSON.stringify(design.formatting_settings) ||
      JSON.stringify(sectionOrder) !== JSON.stringify(design.section_order));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href="/builder"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Saved Versions</span>
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          {designModified && <Badge tone="warning">Unsaved formatting</Badge>}
          {contentModified && <Badge tone="warning">Unsaved content edits</Badge>}
        </div>
      </div>

      <PageHeader
        eyebrow={`Resume Builder · Version #${version.version_number}`}
        title={version.version_name}
        description={`${version.target_role ? `${version.target_role}${version.company_name ? ` (${version.company_name})` : ""} · ` : ""}Original uploaded resume and saved version #${version.version_number} remain immutable.`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              loading={savingDesign}
              onClick={() => void handleSaveDesign()}
              leftIcon={<Save className="size-3.5" />}
            >
              Save settings
            </Button>
            {contentModified && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setSaveVersionOpen(true)}
                leftIcon={<Layers className="size-3.5" />}
              >
                Save as new version
              </Button>
            )}
            <Button
              variant="primary"
              size="sm"
              loading={exportingFormat === "pdf"}
              disabled={exportingFormat !== null}
              onClick={() => void handleExport("pdf")}
              leftIcon={<Download className="size-3.5" />}
            >
              Export PDF
            </Button>
            <Button
              variant="outline"
              size="sm"
              loading={exportingFormat === "docx"}
              disabled={exportingFormat !== null}
              onClick={() => void handleExport("docx")}
              leftIcon={<FileText className="size-3.5" />}
            >
              Export DOCX
            </Button>
          </div>
        }
      />

      {actionError && <ErrorState title="Builder error" description={actionError} />}
      {statusMessage && (
        <div className="flex items-center gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-xs text-ink">
          <CheckCircle2 className="size-4 shrink-0 text-success" aria-hidden="true" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Mobile Edit / Preview Switcher */}
      <div className="flex items-center gap-2 lg:hidden">
        <Button
          variant={mobilePanel === "edit" ? "primary" : "outline"}
          size="sm"
          onClick={() => setMobilePanel("edit")}
          className="flex-1"
        >
          Editor & Settings
        </Button>
        <Button
          variant={mobilePanel === "preview" ? "primary" : "outline"}
          size="sm"
          onClick={() => setMobilePanel("preview")}
          className="flex-1"
        >
          Preview
        </Button>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Panel: Controls & Content Editor */}
        <div
          className={`space-y-4 lg:col-span-5 ${mobilePanel === "preview" ? "hidden lg:block" : ""}`}
        >
          <div className="flex flex-wrap gap-1.5 border-b border-line pb-2">
            <Button
              variant={editorTab === "design" ? "primary" : "ghost"}
              size="sm"
              onClick={() => setEditorTab("design")}
              leftIcon={<Sliders className="size-3.5" />}
            >
              Template & Format
            </Button>
            <Button
              variant={editorTab === "content" ? "primary" : "ghost"}
              size="sm"
              onClick={() => setEditorTab("content")}
              leftIcon={<FileText className="size-3.5" />}
            >
              Content
            </Button>
            <Button
              variant={editorTab === "readability" ? "primary" : "ghost"}
              size="sm"
              onClick={() => setEditorTab("readability")}
              leftIcon={<Eye className="size-3.5" />}
            >
              Readability
            </Button>
          </div>

          {editorTab === "design" && (
            <div className="space-y-4">
              {/* Template Picker */}
              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-sm">Templates</CardTitle>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={handleResetTemplateDefaults}
                      leftIcon={<RotateCcw className="size-3" />}
                    >
                      Reset defaults
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="grid gap-3 sm:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3">
                  {templates.map((tmpl) => {
                    const selected = templateId === tmpl.template_id;
                    return (
                      <button
                        key={tmpl.template_id}
                        type="button"
                        onClick={() => handleSelectTemplate(tmpl.template_id)}
                        className={`cursor-pointer rounded-lg border p-2.5 text-left transition-colors ${
                          selected
                            ? "border-teal bg-teal/5 ring-1 ring-teal"
                            : "border-line bg-surface hover:border-navy/40"
                        }`}
                      >
                        <TemplateThumbnail
                          templateId={tmpl.template_id}
                          accent={
                            selected ? formatting.accent_color : tmpl.default_accent_color
                          }
                        />
                        <p className="mt-2 text-xs font-semibold text-navy">{tmpl.template_name}</p>
                        <p className="mt-0.5 text-[11px] text-muted">{tmpl.recommended_use}</p>
                      </button>
                    );
                  })}
                </CardContent>
              </Card>

              {/* Formatting Settings */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm">Formatting Settings</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label htmlFor="fmt-page-size" className="mb-1 block font-medium text-navy">
                        Page size
                      </label>
                      <select
                        id="fmt-page-size"
                        value={formatting.page_size}
                        onChange={(e) =>
                          setFormatting({ ...formatting, page_size: e.target.value as PageSize })
                        }
                        className="w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                      >
                        <option value="a4">A4 (210 × 297 mm)</option>
                        <option value="letter">US Letter (8.5 × 11 in)</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="fmt-font" className="mb-1 block font-medium text-navy">
                        Font family
                      </label>
                      <select
                        id="fmt-font"
                        value={formatting.font_family}
                        onChange={(e) =>
                          setFormatting({
                            ...formatting,
                            font_family: e.target.value as FontFamily,
                          })
                        }
                        className="w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                      >
                        <option value="helvetica">Helvetica / Arial</option>
                        <option value="calibri">Calibri</option>
                        <option value="times">Times New Roman</option>
                        <option value="georgia">Georgia</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label htmlFor="fmt-body-size" className="mb-1 block font-medium text-navy">
                        Body font ({formatting.body_font_size} pt)
                      </label>
                      <input
                        id="fmt-body-size"
                        type="range"
                        min={9}
                        max={12}
                        step={0.5}
                        value={formatting.body_font_size}
                        onChange={(e) =>
                          setFormatting({
                            ...formatting,
                            body_font_size: Number.parseFloat(e.target.value),
                          })
                        }
                        className="w-full accent-teal"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="fmt-spacing"
                        className="mb-1 block font-medium text-navy"
                      >
                        Section gap ({formatting.section_spacing_pt} pt)
                      </label>
                      <input
                        id="fmt-spacing"
                        type="range"
                        min={6}
                        max={20}
                        step={1}
                        value={formatting.section_spacing_pt}
                        onChange={(e) =>
                          setFormatting({
                            ...formatting,
                            section_spacing_pt: Number.parseFloat(e.target.value),
                          })
                        }
                        className="w-full accent-teal"
                      />
                    </div>
                  </div>

                  <div>
                    <span className="mb-1.5 block font-medium text-navy">Accent color</span>
                    <div className="flex flex-wrap items-center gap-2">
                      {ACCENT_PRESETS.map((hex) => (
                        <button
                          key={hex}
                          type="button"
                          aria-label={`Select accent color ${hex}`}
                          onClick={() => setFormatting({ ...formatting, accent_color: hex })}
                          className={`size-6 cursor-pointer rounded-full border ${
                            formatting.accent_color.toUpperCase() === hex
                              ? "ring-2 ring-teal ring-offset-1"
                              : "border-line"
                          }`}
                          style={{ backgroundColor: hex }}
                        />
                      ))}
                    </div>
                  </div>

                  <label className="flex cursor-pointer items-center gap-2 pt-1">
                    <input
                      type="checkbox"
                      checked={formatting.show_page_numbers}
                      onChange={(e) =>
                        setFormatting({ ...formatting, show_page_numbers: e.target.checked })
                      }
                      className="size-4 accent-teal"
                    />
                    <span className="text-ink">Show page numbers in PDF footer</span>
                  </label>
                </CardContent>
              </Card>

              {/* Section Order & Visibility */}
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Section Order & Visibility</CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5 text-xs">
                  {sectionOrder.map((secId, idx) => {
                    const isHidden = formatting.hidden_sections.includes(secId);
                    return (
                      <div
                        key={secId}
                        className="flex items-center justify-between rounded border border-line bg-canvas px-2.5 py-1.5"
                      >
                        <label className="flex cursor-pointer items-center gap-2">
                          <input
                            type="checkbox"
                            checked={!isHidden}
                            onChange={(e) => {
                              const nextHidden = e.target.checked
                                ? formatting.hidden_sections.filter((s) => s !== secId)
                                : [...formatting.hidden_sections, secId];
                              setFormatting({ ...formatting, hidden_sections: nextHidden });
                            }}
                            className="size-3.5 accent-teal"
                          />
                          <span className={isHidden ? "text-muted line-through" : "text-ink"}>
                            {SECTION_LABELS[secId] ?? secId}
                          </span>
                        </label>
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            aria-label={`Move ${secId} up`}
                            disabled={idx === 0}
                            onClick={() => moveSection(idx, -1)}
                            className="cursor-pointer rounded p-1 text-muted hover:text-navy disabled:opacity-30"
                          >
                            <ArrowUp className="size-3.5" />
                          </button>
                          <button
                            type="button"
                            aria-label={`Move ${secId} down`}
                            disabled={idx === sectionOrder.length - 1}
                            onClick={() => moveSection(idx, 1)}
                            className="cursor-pointer rounded p-1 text-muted hover:text-navy disabled:opacity-30"
                          >
                            <ArrowDown className="size-3.5" />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </CardContent>
              </Card>
            </div>
          )}

          {editorTab === "content" && (
            <div className="space-y-4">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm">Contact Information</CardTitle>
                  <CardDescription>
                    Edits are saved only when you click &ldquo;Save as new version&rdquo;.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5 text-xs">
                  <Input
                    placeholder="Full name"
                    value={draftDoc.contact_information.full_name ?? ""}
                    onChange={(e) =>
                      setDraftDoc({
                        ...draftDoc,
                        contact_information: {
                          ...draftDoc.contact_information,
                          full_name: e.target.value,
                        },
                      })
                    }
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <Input
                      placeholder="Email"
                      value={draftDoc.contact_information.email ?? ""}
                      onChange={(e) =>
                        setDraftDoc({
                          ...draftDoc,
                          contact_information: {
                            ...draftDoc.contact_information,
                            email: e.target.value,
                          },
                        })
                      }
                    />
                    <Input
                      placeholder="Phone"
                      value={draftDoc.contact_information.phone ?? ""}
                      onChange={(e) =>
                        setDraftDoc({
                          ...draftDoc,
                          contact_information: {
                            ...draftDoc.contact_information,
                            phone: e.target.value,
                          },
                        })
                      }
                    />
                  </div>
                  <Input
                    placeholder="Location (optional)"
                    value={draftDoc.contact_information.location ?? ""}
                    onChange={(e) =>
                      setDraftDoc({
                        ...draftDoc,
                        contact_information: {
                          ...draftDoc.contact_information,
                          location: e.target.value,
                        },
                      })
                    }
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Professional Summary</CardTitle>
                </CardHeader>
                <CardContent>
                  <Textarea
                    rows={4}
                    value={draftDoc.professional_summary ?? ""}
                    onChange={(e) =>
                      setDraftDoc({ ...draftDoc, professional_summary: e.target.value })
                    }
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Technical Skills</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5 text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    {draftDoc.technical_skills.map((skill) => (
                      <span
                        key={skill.id}
                        className="inline-flex items-center gap-1 rounded-full border border-line bg-canvas px-2.5 py-0.5 text-xs text-ink"
                      >
                        <span>{skill.name}</span>
                        <button
                          type="button"
                          aria-label={`Remove ${skill.name}`}
                          onClick={() =>
                            setDraftDoc({
                              ...draftDoc,
                              technical_skills: draftDoc.technical_skills.filter(
                                (s) => s.id !== skill.id,
                              ),
                            })
                          }
                          className="cursor-pointer text-muted hover:text-danger"
                        >
                          <Trash2 className="size-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <Input
                      placeholder="Add user-supplied skill"
                      value={newSkillText}
                      onChange={(e) => setNewSkillText(e.target.value)}
                    />
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        const trimmed = newSkillText.trim();
                        if (!trimmed) return;
                        setDraftDoc({
                          ...draftDoc,
                          technical_skills: [
                            ...draftDoc.technical_skills,
                            {
                              id: `user-skill-${Date.now()}`,
                              name: trimmed,
                              category: null,
                              origin: "user_added",
                              evidence_references: [],
                            },
                          ],
                        });
                        setNewSkillText("");
                      }}
                      leftIcon={<Plus className="size-3.5" />}
                    >
                      Add
                    </Button>
                  </div>
                </CardContent>
              </Card>

              {draftDoc.work_experience.length > 0 && (
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Work Experience</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    {draftDoc.work_experience.map((exp, idx) => (
                      <div key={exp.id} className="space-y-2 rounded border border-line p-2.5">
                        <p className="font-semibold text-navy">
                          {exp.job_title} · {exp.organization}
                        </p>
                        <Textarea
                          rows={3}
                          value={exp.responsibilities.join("\n")}
                          onChange={(e) => {
                            const updated = [...draftDoc.work_experience];
                            updated[idx] = {
                              ...exp,
                              origin: "user_corrected",
                              responsibilities: e.target.value
                                .split("\n")
                                .map((l) => l.trim())
                                .filter(Boolean),
                            };
                            setDraftDoc({ ...draftDoc, work_experience: updated });
                          }}
                        />
                      </div>
                    ))}
                  </CardContent>
                </Card>
              )}
            </div>
          )}

          {editorTab === "readability" && (
            <div className="space-y-4">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm">Document Readability Report</CardTitle>
                  <CardDescription>
                    Evaluated against actual generated PDF or DOCX text extraction.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  {latestReadability ? (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas p-3">
                        <div>
                          <p className="text-muted">
                            {latestReadability.output_format.toUpperCase()} Readability Score
                          </p>
                          <p className="text-xl font-semibold text-navy">
                            {latestReadability.ats_readability_score.toFixed(0)} / 100
                          </p>
                        </div>
                        <Badge tone={latestReadability.content_preservation_passed ? "success" : "warning"}>
                          {latestReadability.content_preservation_passed ? "Validated" : "Check warnings"}
                        </Badge>
                      </div>
                      <div className="space-y-1.5">
                        {latestReadability.checks.map((chk) => (
                          <div
                            key={chk.check}
                            className="flex items-center justify-between rounded border border-line px-2.5 py-1.5"
                          >
                            <span className="text-ink">{chk.check.replace(/_/g, " ")}</span>
                            <Badge tone={chk.passed ? "success" : "neutral"}>
                              {chk.passed ? `+${chk.points}` : "0"}
                            </Badge>
                          </div>
                        ))}
                      </div>
                      {latestReadability.warnings.length > 0 && (
                        <div className="rounded border border-warning/40 bg-warning/10 p-2.5 text-ink">
                          <p className="flex items-center gap-1.5 font-semibold">
                            <AlertTriangle className="size-3.5 text-warning" />
                            <span>Warnings</span>
                          </p>
                          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-muted">
                            {latestReadability.warnings.map((w, i) => (
                              <li key={i}>{w}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      <p className="flex items-start gap-1.5 rounded border border-line bg-canvas p-2.5 text-muted">
                        <Info className="mt-0.5 size-3.5 shrink-0 text-navy" />
                        <span>{latestReadability.disclaimer}</span>
                      </p>
                    </>
                  ) : (
                    <p className="text-muted">
                      Export a PDF or DOCX to run full document validation and readability scoring.
                    </p>
                  )}
                </CardContent>
              </Card>

              {exportsList.length > 0 && (
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Recent Exports ({exportsList.length})</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    {exportsList.slice(0, 5).map((exp) => (
                      <div
                        key={exp.id}
                        className="flex items-center justify-between rounded border border-line px-2.5 py-2"
                      >
                        <div>
                          <p className="font-semibold text-navy">
                            {exp.output_format.toUpperCase()} · {exp.template_id}
                          </p>
                          <p className="text-muted">
                            {Math.max(1, Math.round(exp.file_size / 1024))} KB
                            {exp.page_count ? ` · ${exp.page_count} page(s)` : ""}
                          </p>
                        </div>
                        <Badge tone="teal">
                          {exp.readability_report.ats_readability_score.toFixed(0)}/100
                        </Badge>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              )}
            </div>
          )}
        </div>

        {/* Right Panel: Live Preview */}
        <div
          className={`space-y-3 lg:col-span-7 ${mobilePanel === "edit" ? "hidden lg:block" : ""}`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Button
                variant={previewMode === "structured" ? "primary" : "outline"}
                size="sm"
                onClick={() => setPreviewMode("structured")}
              >
                Fast Structured Preview
              </Button>
              <Button
                variant={previewMode === "pdf" ? "primary" : "outline"}
                size="sm"
                loading={previewLoading}
                onClick={() => void handleRefreshPdfPreview()}
                leftIcon={<RefreshCw className="size-3.5" />}
              >
                Actual PDF Preview
              </Button>
            </div>
          </div>

          {previewMode === "structured" ? (
            <div className="space-y-2">
              <p className="text-xs text-muted">
                Approximate structural preview. Click &ldquo;Actual PDF Preview&rdquo; to inspect
                the exact ReportLab pagination and typography.
              </p>
              <FastStructuredPreview
                doc={draftDoc}
                formatting={formatting}
                sectionOrder={sectionOrder}
                templateId={templateId}
              />
            </div>
          ) : pdfPreviewUrl ? (
            <div className="overflow-hidden rounded-lg border border-line bg-white">
              <iframe
                title="Generated PDF Preview"
                src={pdfPreviewUrl}
                className="h-[720px] w-full"
              />
            </div>
          ) : (
            <Card>
              <CardContent className="py-12 text-center text-xs text-muted">
                Click &ldquo;Actual PDF Preview&rdquo; to render the live PDF from the backend.
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      {/* Save New Version Dialog */}
      <Dialog open={saveVersionOpen} onOpenChange={(o) => !savingVersion && setSaveVersionOpen(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Save as a new resume version</DialogTitle>
            <DialogDescription>
              Creates a new immutable resume version with your edited content. Version #
              {version.version_number} (&ldquo;{version.version_name}&rdquo;) remains unchanged.
            </DialogDescription>
          </DialogHeader>
          <div className="py-2">
            <label htmlFor="new-ver-name" className="mb-1.5 block text-xs font-medium text-navy">
              New version name
            </label>
            <Input
              id="new-ver-name"
              value={newVersionName}
              maxLength={160}
              onChange={(e) => setNewVersionName(e.target.value)}
              disabled={savingVersion}
            />
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              size="md"
              disabled={savingVersion}
              onClick={() => setSaveVersionOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="md"
              loading={savingVersion}
              disabled={savingVersion || newVersionName.trim().length < 2}
              onClick={() => void handleSaveNewVersion()}
            >
              Save new version
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
