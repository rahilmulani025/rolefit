"use client";

import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FileCheck2,
  Plus,
  Save,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonCard } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ReviewStatusBadge } from "@/features/candidate-profiles/candidate-profile-card";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  acceptPendingRegeneration,
  confirmCandidateProfile,
  formatCandidateProfileError,
  getCandidateProfileForResume,
  updateCandidateProfile,
  type CandidateProfile,
  type CandidateProfileData,
  type EntryOrigin,
  type EvidenceReference,
} from "@/services/candidate-profiles";
import { getResume, type Resume } from "@/services/resumes";

function OriginBadge({ origin }: { origin: EntryOrigin }) {
  if (origin === "user_added") return <Badge tone="teal">User added</Badge>;
  if (origin === "user_corrected") return <Badge tone="navy">User corrected</Badge>;
  return <Badge tone="neutral">Extracted from resume</Badge>;
}

function EvidenceList({ refs }: { refs: EvidenceReference[] }) {
  if (refs.length === 0) return null;
  return (
    <div className="mt-2 rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
      <p className="font-medium text-ink">Source evidence available</p>
      <ul className="mt-1 space-y-1">
        {refs.map((ref, idx) => (
          <li key={idx} className="break-words">
            {ref.source_page !== null && (
              <span className="mr-1.5 font-medium text-navy">[Page {ref.source_page}]</span>
            )}
            <span>“{ref.source_excerpt}”</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function StringListSection({
  title,
  description,
  items,
  placeholder,
  onChange,
}: {
  title: string;
  description: string;
  items: string[];
  placeholder: string;
  onChange: (next: string[]) => void;
}) {
  const [draft, setDraft] = useState("");

  function handleAdd() {
    const trimmed = draft.trim();
    if (!trimmed) return;
    onChange([...items, trimmed]);
    setDraft("");
  }

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-base">{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {items.length > 0 && (
          <ul className="space-y-2">
            {items.map((item, idx) => (
              <li key={idx} className="flex items-center gap-2">
                <Input
                  value={item}
                  aria-label={`${title} item ${idx + 1}`}
                  onChange={(e) => {
                    const copy = [...items];
                    copy[idx] = e.target.value;
                    onChange(copy);
                  }}
                />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove ${item}`}
                  onClick={() => onChange(items.filter((_, i) => i !== idx))}
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        )}

        <div className="flex items-center gap-2">
          <div className="flex-1">
            <Input
              placeholder={placeholder}
              value={draft}
              aria-label={`Add ${title}`}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAdd();
                }
              }}
            />
          </div>
          <Button variant="outline" size="md" onClick={handleAdd} leftIcon={<Plus className="size-4" />}>
            Add
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

export default function CandidateProfileReviewPage() {
  const params = useParams<{ resumeId: string }>();
  const resumeId = params?.resumeId ?? "";

  const [resume, setResume] = useState<Resume | null>(null);
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [draft, setDraft] = useState<CandidateProfileData | null>(null);
  const [dirty, setDirty] = useState(false);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveNotice, setSaveNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const loadData = useCallback(async () => {
    if (!resumeId) return;
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getClientAccessToken();
      const [r, p] = await Promise.all([
        getResume(token, resumeId),
        getCandidateProfileForResume(token, resumeId),
      ]);
      setResume(r);
      setProfile(p);
      setDraft(p.profile_data);
      setDirty(false);
    } catch (error) {
      setLoadError(formatCandidateProfileError(error));
    } finally {
      setLoading(false);
    }
  }, [resumeId]);

  useEffect(() => {
    if (!resumeId) return;
    const controller = new AbortController();
    void getClientAccessToken()
      .then((token) =>
        Promise.all([
          getResume(token, resumeId, controller.signal),
          getCandidateProfileForResume(token, resumeId, controller.signal),
        ]),
      )
      .then(([r, p]) => {
        if (controller.signal.aborted) return;
        setResume(r);
        setProfile(p);
        setDraft(p.profile_data);
        setDirty(false);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setLoadError(formatCandidateProfileError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [resumeId]);

  useEffect(() => {
    if (!dirty) return;
    function onBeforeUnload(e: BeforeUnloadEvent) {
      e.preventDefault();
    }
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [dirty]);

  function updateDraft(updater: (prev: CandidateProfileData) => CandidateProfileData) {
    setDraft((prev) => (prev ? updater(prev) : prev));
    setDirty(true);
    setSaveNotice(null);
    setSaveError(null);
  }

  async function handleSave(): Promise<CandidateProfile | null> {
    if (!profile || !draft || saving) return null;
    setSaving(true);
    setSaveError(null);
    setSaveNotice(null);
    try {
      const token = await getClientAccessToken();
      const updated = await updateCandidateProfile(token, profile.id, draft);
      setProfile(updated);
      setDraft(updated.profile_data);
      setDirty(false);
      setSaveNotice("Changes saved.");
      return updated;
    } catch (error) {
      setSaveError(formatCandidateProfileError(error));
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function handleConfirm() {
    if (!profile || confirming) return;
    setConfirming(true);
    setSaveError(null);
    setSaveNotice(null);
    try {
      if (dirty) {
        const saved = await handleSave();
        if (!saved) {
          setConfirming(false);
          return;
        }
      }
      const token = await getClientAccessToken();
      const confirmed = await confirmCandidateProfile(token, profile.id);
      setProfile(confirmed);
      setDraft(confirmed.profile_data);
      setDirty(false);
      setSaveNotice("Candidate profile confirmed and ready for future job analysis.");
    } catch (error) {
      setSaveError(formatCandidateProfileError(error));
    } finally {
      setConfirming(false);
    }
  }

  async function handleAcceptRegen() {
    if (!profile) return;
    setSaveError(null);
    try {
      const token = await getClientAccessToken();
      const updated = await acceptPendingRegeneration(token, profile.id);
      setProfile(updated);
      setDraft(updated.profile_data);
      setDirty(false);
      setSaveNotice("Loaded regenerated AI profile draft.");
    } catch (error) {
      setSaveError(formatCandidateProfileError(error));
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  if (loadError || !profile || !draft) {
    return (
      <div className="space-y-6">
        <Link
          href={`/resumes/${resumeId}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to Resume Details</span>
        </Link>
        <ErrorState
          title="Candidate profile unavailable"
          description={loadError ?? "Generate a candidate profile from the resume details page first."}
          action={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => void loadData()}>
                Try again
              </Button>
              <Link
                href={`/resumes/${resumeId}`}
                className={buttonClassName({ variant: "primary", size: "sm" })}
              >
                Go to Resume Details
              </Link>
            </div>
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          href={`/resumes/${resumeId}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-navy"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          <span>Back to {resume?.display_name ?? "Resume Details"}</span>
        </Link>
      </div>

      <PageHeader
        eyebrow="Candidate Profile Review"
        title={resume?.display_name ?? "Candidate Profile"}
        description={`Extracted via ${profile.provider} (${profile.model}) · Prompt ${profile.prompt_version}. Review, correct, and confirm before using in job analysis.`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <ReviewStatusBadge status={profile.review_status} />
            <Button
              variant="outline"
              size="sm"
              loading={saving}
              disabled={!dirty || confirming}
              onClick={() => void handleSave()}
              leftIcon={<Save className="size-4" />}
            >
              Save changes
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={confirming}
              disabled={saving}
              onClick={() => void handleConfirm()}
              leftIcon={<FileCheck2 className="size-4" />}
            >
              Confirm profile
            </Button>
          </div>
        }
      />

      {dirty && (
        <div
          role="status"
          className="rounded-xl border border-warning/30 bg-warning-soft/50 px-4 py-2.5 text-xs font-medium text-ink"
        >
          You have unsaved edits. Click <strong>Save changes</strong> or{" "}
          <strong>Confirm profile</strong> before leaving this page.
        </div>
      )}

      {saveNotice && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-success/25 bg-success-soft/60 px-4 py-2.5 text-xs font-medium text-ink"
        >
          <CheckCircle2 className="size-4 shrink-0 text-success" aria-hidden="true" />
          <span>{saveNotice}</span>
        </div>
      )}

      {saveError && <ErrorState title="Could not update profile" description={saveError} />}

      {profile.pending_ai_profile_data && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-teal/30 bg-teal-soft/50 px-4 py-3 text-xs text-ink">
          <span>
            A newer AI regeneration draft is waiting. Your current edits are preserved until you
            accept it.
          </span>
          <Button variant="secondary" size="sm" onClick={() => void handleAcceptRegen()}>
            Accept new AI draft
          </Button>
        </div>
      )}

      {draft.warnings.length > 0 && (
        <Card className="border-warning/30 bg-warning-soft/30">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <AlertTriangle className="size-4 text-warning" aria-hidden="true" />
              <span>Evidence & grounding notices ({draft.warnings.length})</span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-1.5 text-xs text-ink">
              {draft.warnings.map((w, idx) => (
                <li key={idx} className="flex flex-wrap items-baseline gap-2">
                  <Badge tone="warning">{w.code}</Badge>
                  <span>{w.message}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* Professional Summary */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Professional summary</CardTitle>
          <CardDescription>
            Edit or clear if your resume does not include a summary.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Textarea
            label="Summary"
            rows={4}
            value={draft.professional_summary ?? ""}
            onChange={(e) =>
              updateDraft((prev) => ({
                ...prev,
                professional_summary: e.target.value.trim() ? e.target.value : null,
              }))
            }
          />
        </CardContent>
      </Card>

      {/* Technical Skills */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">
                Technical skills ({draft.technical_skills.length})
              </CardTitle>
              <CardDescription>
                Skills verified against your resume text, plus any you add manually.
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Plus className="size-4" />}
              onClick={() =>
                updateDraft((prev) => ({
                  ...prev,
                  technical_skills: [
                    ...prev.technical_skills,
                    {
                      name: "",
                      category: null,
                      origin: "user_added",
                      evidence_references: [],
                    },
                  ],
                }))
              }
            >
              Add skill
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {draft.technical_skills.map((skill, idx) => (
            <div key={idx} className="rounded-lg border border-line bg-canvas/50 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <OriginBadge origin={skill.origin} />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove skill ${skill.name || idx + 1}`}
                  onClick={() =>
                    updateDraft((prev) => ({
                      ...prev,
                      technical_skills: prev.technical_skills.filter((_, i) => i !== idx),
                    }))
                  }
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  label="Skill name"
                  value={skill.name}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.technical_skills];
                      next[idx] = {
                        ...skill,
                        name: e.target.value,
                        origin: skill.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, technical_skills: next };
                    })
                  }
                />
                <Input
                  label="Category (optional)"
                  value={skill.category ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.technical_skills];
                      next[idx] = {
                        ...skill,
                        category: e.target.value.trim() ? e.target.value : null,
                        origin: skill.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, technical_skills: next };
                    })
                  }
                />
              </div>
              <EvidenceList refs={skill.evidence_references} />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Work Experience */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">
                Work experience ({draft.work_experience.length})
              </CardTitle>
              <CardDescription>Employment history extracted from your resume.</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Plus className="size-4" />}
              onClick={() =>
                updateDraft((prev) => ({
                  ...prev,
                  work_experience: [
                    ...prev.work_experience,
                    {
                      organization: "",
                      job_title: "",
                      start_date: null,
                      end_date: null,
                      description: null,
                      responsibilities: [],
                      technologies: [],
                      achievements: [],
                      origin: "user_added",
                      evidence_references: [],
                    },
                  ],
                }))
              }
            >
              Add experience
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {draft.work_experience.map((exp, idx) => (
            <div key={idx} className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
              <div className="flex items-center justify-between gap-2">
                <OriginBadge origin={exp.origin} />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove experience ${exp.job_title || idx + 1}`}
                  onClick={() =>
                    updateDraft((prev) => ({
                      ...prev,
                      work_experience: prev.work_experience.filter((_, i) => i !== idx),
                    }))
                  }
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  label="Job title"
                  value={exp.job_title}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.work_experience];
                      next[idx] = {
                        ...exp,
                        job_title: e.target.value,
                        origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, work_experience: next };
                    })
                  }
                />
                <Input
                  label="Organization"
                  value={exp.organization}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.work_experience];
                      next[idx] = {
                        ...exp,
                        organization: e.target.value,
                        origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, work_experience: next };
                    })
                  }
                />
                <Input
                  label="Start date"
                  value={exp.start_date ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.work_experience];
                      next[idx] = {
                        ...exp,
                        start_date: e.target.value || null,
                        origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, work_experience: next };
                    })
                  }
                />
                <Input
                  label="End date"
                  value={exp.end_date ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.work_experience];
                      next[idx] = {
                        ...exp,
                        end_date: e.target.value || null,
                        origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, work_experience: next };
                    })
                  }
                />
              </div>
              <Textarea
                label="Responsibilities (one per line)"
                rows={3}
                value={exp.responsibilities.join("\n")}
                onChange={(e) =>
                  updateDraft((prev) => {
                    const next = [...prev.work_experience];
                    next[idx] = {
                      ...exp,
                      responsibilities: e.target.value
                        .split("\n")
                        .map((l) => l.trim())
                        .filter(Boolean),
                      origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                    };
                    return { ...prev, work_experience: next };
                  })
                }
              />
              <EvidenceList refs={exp.evidence_references} />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Internships */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">Internships ({draft.internships.length})</CardTitle>
              <CardDescription>Internship roles and training.</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Plus className="size-4" />}
              onClick={() =>
                updateDraft((prev) => ({
                  ...prev,
                  internships: [
                    ...prev.internships,
                    {
                      organization: "",
                      job_title: "",
                      start_date: null,
                      end_date: null,
                      description: null,
                      responsibilities: [],
                      technologies: [],
                      achievements: [],
                      origin: "user_added",
                      evidence_references: [],
                    },
                  ],
                }))
              }
            >
              Add internship
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {draft.internships.map((exp, idx) => (
            <div key={idx} className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
              <div className="flex items-center justify-between gap-2">
                <OriginBadge origin={exp.origin} />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove internship ${exp.job_title || idx + 1}`}
                  onClick={() =>
                    updateDraft((prev) => ({
                      ...prev,
                      internships: prev.internships.filter((_, i) => i !== idx),
                    }))
                  }
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  label="Role title"
                  value={exp.job_title}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.internships];
                      next[idx] = {
                        ...exp,
                        job_title: e.target.value,
                        origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, internships: next };
                    })
                  }
                />
                <Input
                  label="Organization"
                  value={exp.organization}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.internships];
                      next[idx] = {
                        ...exp,
                        organization: e.target.value,
                        origin: exp.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, internships: next };
                    })
                  }
                />
              </div>
              <EvidenceList refs={exp.evidence_references} />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Education */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">Education ({draft.education.length})</CardTitle>
              <CardDescription>Degrees, institutions, and academic credentials.</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Plus className="size-4" />}
              onClick={() =>
                updateDraft((prev) => ({
                  ...prev,
                  education: [
                    ...prev.education,
                    {
                      institution: "",
                      degree: null,
                      specialization: null,
                      start_date: null,
                      end_date: null,
                      grade: null,
                      origin: "user_added",
                      evidence_references: [],
                    },
                  ],
                }))
              }
            >
              Add education
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {draft.education.map((edu, idx) => (
            <div key={idx} className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
              <div className="flex items-center justify-between gap-2">
                <OriginBadge origin={edu.origin} />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove education ${edu.institution || idx + 1}`}
                  onClick={() =>
                    updateDraft((prev) => ({
                      ...prev,
                      education: prev.education.filter((_, i) => i !== idx),
                    }))
                  }
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  label="Institution"
                  value={edu.institution}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.education];
                      next[idx] = {
                        ...edu,
                        institution: e.target.value,
                        origin: edu.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, education: next };
                    })
                  }
                />
                <Input
                  label="Degree"
                  value={edu.degree ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.education];
                      next[idx] = {
                        ...edu,
                        degree: e.target.value || null,
                        origin: edu.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, education: next };
                    })
                  }
                />
                <Input
                  label="Specialization"
                  value={edu.specialization ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.education];
                      next[idx] = {
                        ...edu,
                        specialization: e.target.value || null,
                        origin: edu.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, education: next };
                    })
                  }
                />
                <Input
                  label="Grade / GPA"
                  value={edu.grade ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.education];
                      next[idx] = {
                        ...edu,
                        grade: e.target.value || null,
                        origin: edu.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, education: next };
                    })
                  }
                />
              </div>
              <EvidenceList refs={edu.evidence_references} />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Projects */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">Projects ({draft.projects.length})</CardTitle>
              <CardDescription>Academic, personal, or production projects.</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Plus className="size-4" />}
              onClick={() =>
                updateDraft((prev) => ({
                  ...prev,
                  projects: [
                    ...prev.projects,
                    {
                      title: "",
                      description: null,
                      technologies: [],
                      responsibilities: [],
                      outcomes: [],
                      links: [],
                      origin: "user_added",
                      evidence_references: [],
                    },
                  ],
                }))
              }
            >
              Add project
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {draft.projects.map((proj, idx) => (
            <div key={idx} className="space-y-3 rounded-lg border border-line bg-canvas/50 p-4">
              <div className="flex items-center justify-between gap-2">
                <OriginBadge origin={proj.origin} />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove project ${proj.title || idx + 1}`}
                  onClick={() =>
                    updateDraft((prev) => ({
                      ...prev,
                      projects: prev.projects.filter((_, i) => i !== idx),
                    }))
                  }
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </div>
              <Input
                label="Project title"
                value={proj.title}
                onChange={(e) =>
                  updateDraft((prev) => {
                    const next = [...prev.projects];
                    next[idx] = {
                      ...proj,
                      title: e.target.value,
                      origin: proj.origin === "user_added" ? "user_added" : "user_corrected",
                    };
                    return { ...prev, projects: next };
                  })
                }
              />
              <Textarea
                label="Description"
                rows={2}
                value={proj.description ?? ""}
                onChange={(e) =>
                  updateDraft((prev) => {
                    const next = [...prev.projects];
                    next[idx] = {
                      ...proj,
                      description: e.target.value || null,
                      origin: proj.origin === "user_added" ? "user_added" : "user_corrected",
                    };
                    return { ...prev, projects: next };
                  })
                }
              />
              <EvidenceList refs={proj.evidence_references} />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Certifications */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">
                Certifications ({draft.certifications.length})
              </CardTitle>
              <CardDescription>Verified credentials and licenses.</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Plus className="size-4" />}
              onClick={() =>
                updateDraft((prev) => ({
                  ...prev,
                  certifications: [
                    ...prev.certifications,
                    {
                      name: "",
                      issuer: null,
                      issue_date: null,
                      expiry_date: null,
                      origin: "user_added",
                      evidence_references: [],
                    },
                  ],
                }))
              }
            >
              Add certification
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {draft.certifications.map((cert, idx) => (
            <div key={idx} className="space-y-2 rounded-lg border border-line bg-canvas/50 p-3">
              <div className="flex items-center justify-between gap-2">
                <OriginBadge origin={cert.origin} />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove certification ${cert.name || idx + 1}`}
                  onClick={() =>
                    updateDraft((prev) => ({
                      ...prev,
                      certifications: prev.certifications.filter((_, i) => i !== idx),
                    }))
                  }
                >
                  <Trash2 className="size-4 text-danger" aria-hidden="true" />
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  label="Certification name"
                  value={cert.name}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.certifications];
                      next[idx] = {
                        ...cert,
                        name: e.target.value,
                        origin: cert.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, certifications: next };
                    })
                  }
                />
                <Input
                  label="Issuer"
                  value={cert.issuer ?? ""}
                  onChange={(e) =>
                    updateDraft((prev) => {
                      const next = [...prev.certifications];
                      next[idx] = {
                        ...cert,
                        issuer: e.target.value || null,
                        origin: cert.origin === "user_added" ? "user_added" : "user_corrected",
                      };
                      return { ...prev, certifications: next };
                    })
                  }
                />
              </div>
              <EvidenceList refs={cert.evidence_references} />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* String list sections */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <StringListSection
          title="Soft skills"
          description="Communication, leadership, or interpersonal skills."
          items={draft.soft_skills}
          placeholder="e.g., Technical mentoring"
          onChange={(next) => updateDraft((prev) => ({ ...prev, soft_skills: next }))}
        />
        <StringListSection
          title="Achievements"
          description="Awards, honors, or notable recognitions."
          items={draft.achievements}
          placeholder="e.g., Dean's List 2025"
          onChange={(next) => updateDraft((prev) => ({ ...prev, achievements: next }))}
        />
        <StringListSection
          title="Languages"
          description="Spoken or written languages."
          items={draft.languages}
          placeholder="e.g., English (Fluent)"
          onChange={(next) => updateDraft((prev) => ({ ...prev, languages: next }))}
        />
        <StringListSection
          title="Additional information"
          description="Volunteering, publications, or other relevant notes."
          items={draft.additional_information}
          placeholder="e.g., Open-source contributor"
          onChange={(next) => updateDraft((prev) => ({ ...prev, additional_information: next }))}
        />
      </div>
    </div>
  );
}
