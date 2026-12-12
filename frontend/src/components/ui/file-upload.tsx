"use client";

import { FileText, Upload, X } from "lucide-react";
import { useId, useRef, useState, type DragEvent, type KeyboardEvent } from "react";
import { cn } from "@/lib/cn";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export type SelectedResumeFile = {
  file: File;
  name: string;
  sizeBytes: number;
  extension: "PDF" | "DOCX";
};

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB

const ACCEPTED_MIME_TYPES = new Set([
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
]);

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function validateResumeFile(file: File): { valid: true; data: SelectedResumeFile } | { valid: false; error: string } {
  const lower = file.name.toLowerCase();
  const isPdf = lower.endsWith(".pdf");
  const isDocx = lower.endsWith(".docx");

  if (!isPdf && !isDocx) {
    return {
      valid: false,
      error: "Unsupported file format. Please choose a PDF (.pdf) or Word (.docx) resume.",
    };
  }

  if (file.type && !ACCEPTED_MIME_TYPES.has(file.type)) {
    return {
      valid: false,
      error: "The selected file type does not match PDF or DOCX. Please check the file and try again.",
    };
  }

  if (file.size === 0) {
    return {
      valid: false,
      error: "The selected file is empty. Please choose a valid resume document.",
    };
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    return {
      valid: false,
      error: `File size exceeds the 5 MB limit (${formatBytes(file.size)}). Please upload a smaller PDF or DOCX.`,
    };
  }

  return {
    valid: true,
    data: {
      file,
      name: file.name,
      sizeBytes: file.size,
      extension: isPdf ? "PDF" : "DOCX",
    },
  };
}

export function FileUpload({
  selectedFile,
  onFileSelect,
  onFileRemove,
  label = "Resume document",
  helperText = "PDF or DOCX up to 5 MB. Your original file is preserved when server upload is enabled in Milestone 3.",
  error: externalError,
  className,
}: {
  selectedFile: SelectedResumeFile | null;
  onFileSelect: (file: SelectedResumeFile) => void;
  onFileRemove: () => void;
  label?: string;
  helperText?: string;
  error?: string;
  className?: string;
}) {
  const inputId = useId();
  const labelId = `${inputId}-label`;
  const errorId = `${inputId}-error`;
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const displayedError = externalError ?? validationError ?? undefined;

  function handleIncomingFile(file: File | undefined) {
    if (!file) return;
    const result = validateResumeFile(file);
    if (!result.valid) {
      setValidationError(result.error);
      return;
    }
    setValidationError(null);
    onFileSelect(result.data);
  }

  function handleDragOver(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(true);
  }

  function handleDragLeave(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    handleIncomingFile(file);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      inputRef.current?.click();
    }
  }

  return (
    <div className={cn("flex flex-col gap-2", className)}>
      <label id={labelId} htmlFor={inputId} className="text-sm font-medium text-ink">
        {label}
      </label>

      {!selectedFile ? (
        <div
          role="button"
          tabIndex={0}
          aria-labelledby={labelId}
          aria-describedby={displayedError ? errorId : undefined}
          onClick={() => inputRef.current?.click()}
          onKeyDown={handleKeyDown}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={cn(
            "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors",
            "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy",
            isDragging
              ? "border-teal bg-teal-soft/40"
              : displayedError
                ? "border-danger bg-danger-soft/30"
                : "border-line-strong bg-surface hover:border-navy/40 hover:bg-surface-subtle/50",
          )}
        >
          <div className="mb-3 flex size-10 items-center justify-center rounded-lg border border-line bg-surface-subtle text-navy">
            <Upload className="size-5" aria-hidden="true" />
          </div>
          <p className="text-sm font-medium text-navy">
            Drag and drop your resume here, or{" "}
            <span className="text-teal underline underline-offset-4">browse files</span>
          </p>
          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-muted">{helperText}</p>
        </div>
      ) : (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-4">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-teal-soft text-teal-hover">
              <FileText className="size-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <p className="truncate text-sm font-semibold text-navy">{selectedFile.name}</p>
                <Badge tone="teal">{selectedFile.extension}</Badge>
              </div>
              <p className="mt-0.5 text-xs text-muted">
                {formatBytes(selectedFile.sizeBytes)} · Validated locally (upload pending Milestone 3)
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <Button
              variant="outline"
              size="sm"
              onClick={() => inputRef.current?.click()}
              aria-label={`Replace ${selectedFile.name}`}
            >
              Replace
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setValidationError(null);
                if (inputRef.current) inputRef.current.value = "";
                onFileRemove();
              }}
              aria-label={`Remove ${selectedFile.name}`}
              leftIcon={<X className="size-4" />}
            >
              Remove
            </Button>
          </div>
        </div>
      )}

      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        className="sr-only"
        onChange={(event) => {
          handleIncomingFile(event.target.files?.[0]);
        }}
      />

      {displayedError && (
        <p id={errorId} role="alert" className="text-xs font-medium text-danger">
          {displayedError}
        </p>
      )}
    </div>
  );
}
