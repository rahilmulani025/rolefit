"use client";

import { Loader2, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { FileUpload, type SelectedResumeFile } from "@/components/ui/file-upload";
import { Input } from "@/components/ui/input";
import { getClientAccessToken } from "@/lib/auth/session-token";
import { formatResumeError, uploadResume, type Resume } from "@/services/resumes";

export function ResumeUploadPanel({
  onUploaded,
  title = "Upload a resume",
  description = "Accepted formats: PDF (.pdf) and Word (.docx) up to 5 MB. Your original document is stored privately.",
  compact = false,
}: {
  onUploaded: (resume: Resume) => void;
  title?: string;
  description?: string;
  compact?: boolean;
}) {
  const [selectedFile, setSelectedFile] = useState<SelectedResumeFile | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [displayNameError, setDisplayNameError] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [phase, setPhase] = useState<"idle" | "uploading">("idle");
  const abortRef = useRef<AbortController | null>(null);

  function handleSelectFile(file: SelectedResumeFile) {
    setSelectedFile(file);
    setUploadError(null);
    setDisplayNameError(null);
    if (!displayName.trim()) {
      const stem = file.name.replace(/\.(pdf|docx)$/i, "").replace(/[_-]+/g, " ").trim();
      setDisplayName(stem.slice(0, 150));
    }
  }

  function handleRemoveFile() {
    setSelectedFile(null);
    setUploadError(null);
    setDisplayNameError(null);
  }

  function handleCancelUpload() {
    abortRef.current?.abort();
  }

  async function handleSubmit() {
    if (!selectedFile || phase === "uploading") return;

    const trimmedName = displayName.trim();
    if (displayName.length > 0 && !trimmedName) {
      setDisplayNameError("Display name cannot be only spaces.");
      return;
    }
    if (trimmedName.length > 150) {
      setDisplayNameError("Display name must be 150 characters or fewer.");
      return;
    }

    setDisplayNameError(null);
    setUploadError(null);
    setPhase("uploading");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const token = await getClientAccessToken();
      const created = await uploadResume(
        token,
        {
          file: selectedFile.file,
          displayName: trimmedName || undefined,
        },
        controller.signal,
      );
      setSelectedFile(null);
      setDisplayName("");
      onUploaded(created);
    } catch (error) {
      setUploadError(formatResumeError(error));
    } finally {
      abortRef.current = null;
      setPhase("idle");
    }
  }

  const content = (
    <div className="space-y-4">
      <FileUpload
        selectedFile={selectedFile}
        onFileSelect={handleSelectFile}
        onFileRemove={handleRemoveFile}
        helperText="PDF or DOCX up to 5 MB. Original documents are stored privately and extracted on upload."
      />

      {selectedFile && (
        <div className="space-y-4 rounded-xl border border-line bg-canvas/70 p-4">
          <Input
            label="Display name (optional)"
            placeholder="e.g., Backend Engineer Resume"
            hint="1–150 characters. Defaults to the file name if left blank."
            value={displayName}
            disabled={phase === "uploading"}
            onChange={(e) => {
              setDisplayName(e.target.value);
              if (displayNameError) setDisplayNameError(null);
            }}
            error={displayNameError ?? undefined}
          />

          {phase === "uploading" && (
            <div
              role="status"
              aria-live="polite"
              className="flex items-center gap-3 rounded-lg border border-teal/25 bg-teal-soft/50 px-3.5 py-2.5 text-xs font-medium text-navy"
            >
              <Loader2 className="size-4 shrink-0 animate-spin text-teal" aria-hidden="true" />
              <span>Uploading and extracting resume text…</span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-end gap-2.5">
            {phase === "uploading" ? (
              <Button
                variant="outline"
                size="sm"
                onClick={handleCancelUpload}
                leftIcon={<X className="size-4" />}
              >
                Cancel upload
              </Button>
            ) : (
              <Button
                variant="primary"
                size="md"
                onClick={() => void handleSubmit()}
                leftIcon={<Upload className="size-4" />}
              >
                Upload and process resume
              </Button>
            )}
          </div>
        </div>
      )}

      {uploadError && (
        <ErrorState
          title="Could not process resume"
          description={uploadError}
        />
      )}
    </div>
  );

  if (compact) {
    return content;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
