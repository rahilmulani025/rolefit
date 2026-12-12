"use client";

import { FileText, Plus, Upload } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { FileUpload, type SelectedResumeFile } from "@/components/ui/file-upload";
import { PageHeader } from "@/components/ui/page-header";
import { SectionHeading } from "@/components/ui/section-heading";
import { ResumeList, type LocalResumeItem } from "@/features/resumes/resume-list";

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ResumesPage() {
  const [selectedFile, setSelectedFile] = useState<SelectedResumeFile | null>(null);
  const [stagedResumes, setStagedResumes] = useState<LocalResumeItem[]>([]);
  const [showUploadPanel, setShowUploadPanel] = useState(true);

  function handleStageFile() {
    if (!selectedFile) return;
    const item: LocalResumeItem = {
      id: `${selectedFile.name}-${Date.now()}`,
      name: selectedFile.name,
      extension: selectedFile.extension,
      sizeLabel: formatFileSize(selectedFile.sizeBytes),
      selectedDateLabel: new Date().toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      }),
    };
    setStagedResumes((prev) => [item, ...prev]);
    setSelectedFile(null);
  }

  return (
      <div className="space-y-8">
        <PageHeader
          eyebrow="Workspace"
          title="My Resumes"
          description="Select a PDF or DOCX resume to validate its format and prepare it for role analysis."
          actions={
            <Button
              variant="primary"
              size="md"
              leftIcon={<Plus className="size-4" />}
              onClick={() => setShowUploadPanel((prev) => !prev)}
            >
              {showUploadPanel ? "Hide upload panel" : "Upload resume"}
            </Button>
          }
        />

        <ErrorState
          tone="info"
          title="Resume storage and parsing activate in Milestone 3"
          description="Files selected here are validated locally in your browser. RoleFit does not upload, store, or parse resume content on the server yet."
        />

        {showUploadPanel && (
          <Card>
            <CardHeader>
              <CardTitle>Add a resume</CardTitle>
              <CardDescription>
                Accepted formats: PDF (.pdf) and Word (.docx) up to 5 MB. Original files are always
                preserved once storage is connected.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <FileUpload
                selectedFile={selectedFile}
                onFileSelect={setSelectedFile}
                onFileRemove={() => setSelectedFile(null)}
              />
              {selectedFile && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-canvas px-4 py-3">
                  <p className="text-xs text-muted">
                    Ready to stage locally in this session (not uploaded to server).
                  </p>
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<Upload className="size-4" />}
                    onClick={handleStageFile}
                  >
                    Stage for local preview
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        <section aria-label="Resume list" className="space-y-4">
          <SectionHeading
            title="Saved resumes"
            description="Your uploaded and versioned resumes will appear here."
          />

          {stagedResumes.length === 0 ? (
            <EmptyState
              icon={<FileText className="size-5" />}
              title="No resumes saved yet"
              description="Select a PDF or DOCX resume above to test client-side validation and preview how your resume list will appear."
              action={
                !showUploadPanel ? (
                  <Button
                    variant="primary"
                    size="md"
                    leftIcon={<Upload className="size-4" />}
                    onClick={() => setShowUploadPanel(true)}
                  >
                    Select a resume
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <ResumeList
              items={stagedResumes}
              onRemove={(id) => setStagedResumes((prev) => prev.filter((item) => item.id !== id))}
            />
          )}
        </section>
      </div>
  );
}
