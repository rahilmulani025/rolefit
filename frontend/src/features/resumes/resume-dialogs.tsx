"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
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
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  deleteResume,
  formatResumeError,
  renameResume,
  type Resume,
} from "@/services/resumes";

function RenameResumeForm({
  resume,
  onCancel,
  onRenamed,
}: {
  resume: Resume;
  onCancel: () => void;
  onRenamed: (updated: Resume) => void;
}) {
  const [name, setName] = useState(resume.display_name);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;

    const trimmed = name.trim();
    if (!trimmed) {
      setFieldError("Enter a display name.");
      return;
    }
    if (trimmed.length > 150) {
      setFieldError("Display name must be 150 characters or fewer.");
      return;
    }

    setFieldError(null);
    setSubmitError(null);
    setSaving(true);
    try {
      const token = await getClientAccessToken();
      const updated = await renameResume(token, resume.id, trimmed);
      onRenamed(updated);
    } catch (error) {
      setSubmitError(formatResumeError(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-4">
      <Input
        label="Display name"
        value={name}
        disabled={saving}
        onChange={(e) => {
          setName(e.target.value);
          if (fieldError) setFieldError(null);
        }}
        error={fieldError ?? undefined}
        required
      />

      {submitError && <ErrorState title="Rename failed" description={submitError} />}

      <DialogFooter>
        <Button variant="outline" size="md" disabled={saving} onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" loading={saving}>
          Save name
        </Button>
      </DialogFooter>
    </form>
  );
}

export function RenameResumeDialog({
  resume,
  open,
  onOpenChange,
  onRenamed,
}: {
  resume: Resume | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onRenamed: (updated: Resume) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Rename resume</DialogTitle>
          <DialogDescription>
            Update the display label for{" "}
            <span className="font-medium text-ink">{resume?.original_filename}</span>. Your
            original uploaded file is not modified.
          </DialogDescription>
        </DialogHeader>

        {open && resume && (
          <RenameResumeForm
            key={resume.id}
            resume={resume}
            onCancel={() => onOpenChange(false)}
            onRenamed={(updated) => {
              onRenamed(updated);
              onOpenChange(false);
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

export function DeleteResumeDialog({
  resume,
  open,
  onOpenChange,
  onDeleted,
}: {
  resume: Resume | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onDeleted: (resumeId: string) => void;
}) {
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  function handleOpenChange(next: boolean) {
    if (deleting) return;
    if (!next) setDeleteError(null);
    onOpenChange(next);
  }

  async function handleConfirmDelete() {
    if (!resume || deleting) return;
    setDeleteError(null);
    setDeleting(true);
    try {
      const token = await getClientAccessToken();
      await deleteResume(token, resume.id);
      onDeleted(resume.id);
      onOpenChange(false);
    } catch (error) {
      setDeleteError(formatResumeError(error));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete resume permanently?</DialogTitle>
          <DialogDescription>
            This permanently deletes{" "}
            <span className="font-semibold text-ink">{resume?.display_name}</span> (
            <span className="break-all">{resume?.original_filename}</span>), the stored original
            document, and its extracted text. This action cannot be undone.
          </DialogDescription>
        </DialogHeader>

        {deleteError && (
          <div className="mt-4">
            <ErrorState title="Could not delete resume" description={deleteError} />
          </div>
        )}

        <DialogFooter>
          <Button
            variant="outline"
            size="md"
            disabled={deleting}
            onClick={() => handleOpenChange(false)}
          >
            Cancel
          </Button>
          <Button
            variant="danger"
            size="md"
            loading={deleting}
            onClick={() => void handleConfirmDelete()}
          >
            Delete resume
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
