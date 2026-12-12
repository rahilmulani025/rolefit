"use client";

import {
  ArrowRight,
  Download,
  Eye,
  FileText,
  MoreHorizontal,
  Pencil,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ResumeStatusBadge } from "@/features/resumes/resume-status-badge";
import {
  formatResumeExtension,
  formatResumeFileSize,
  isResumeSelectable,
  type Resume,
} from "@/services/resumes";

function formatShortDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function ResumeList({
  items,
  total,
  downloadingId,
  onDownload,
  onRename,
  onDelete,
}: {
  items: Resume[];
  total: number;
  downloadingId: string | null;
  onDownload: (resume: Resume) => void;
  onRename: (resume: Resume) => void;
  onDelete: (resume: Resume) => void;
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <div className="border-b border-line bg-canvas/60 px-4 py-3 sm:px-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-semibold tracking-wide text-navy uppercase">
            Saved resumes ({total})
          </p>
          <span className="text-xs text-muted">Private storage · Owner-only access</span>
        </div>
      </div>

      <ul className="divide-y divide-line">
        {items.map((item) => {
          const ext = formatResumeExtension(item.content_type, item.original_filename);
          const usable = isResumeSelectable(item);
          const isDownloading = downloadingId === item.id;

          return (
            <li
              key={item.id}
              className="flex flex-col justify-between gap-3 px-4 py-4 sm:flex-row sm:items-center sm:px-5"
            >
              <div className="flex min-w-0 items-start gap-3">
                <div className="mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-lg bg-teal-soft text-teal-hover">
                  <FileText className="size-5" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/resumes/${item.id}`}
                      className="truncate text-sm font-semibold text-navy hover:underline"
                    >
                      {item.display_name}
                    </Link>
                    <Badge tone="teal">{ext}</Badge>
                    <ResumeStatusBadge status={item.processing_status} />
                  </div>
                  <p className="mt-1 truncate text-xs text-muted">
                    {item.original_filename} · {formatResumeFileSize(item.file_size)} · Uploaded{" "}
                    {formatShortDate(item.created_at)}
                    {item.updated_at !== item.created_at
                      ? ` · Updated ${formatShortDate(item.updated_at)}`
                      : ""}
                  </p>
                  {item.processing_error && (
                    <p className="mt-1 text-xs font-medium text-danger">{item.processing_error}</p>
                  )}
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-2 self-end sm:self-center">
                <Link
                  href={`/resumes/${item.id}`}
                  className="rounded-lg border border-line-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:bg-surface-subtle"
                >
                  Review
                </Link>

                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="outline"
                      size="sm"
                      aria-label={`Actions for ${item.display_name}`}
                      rightIcon={<MoreHorizontal className="size-4" />}
                    >
                      Actions
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuLabel>Resume actions</DropdownMenuLabel>
                    <DropdownMenuItem asChild>
                      <Link href={`/resumes/${item.id}`} className="flex items-center gap-2">
                        <Eye className="size-4 text-navy" aria-hidden="true" />
                        <span>View details & extraction</span>
                      </Link>
                    </DropdownMenuItem>
                    <DropdownMenuItem
                      disabled={isDownloading}
                      onSelect={() => onDownload(item)}
                    >
                      <Download className="size-4 text-navy" aria-hidden="true" />
                      <span>{isDownloading ? "Preparing download…" : "Download original"}</span>
                    </DropdownMenuItem>
                    {usable ? (
                      <DropdownMenuItem asChild>
                        <Link
                          href={`/analysis/new?resumeId=${encodeURIComponent(item.id)}`}
                          className="flex items-center gap-2"
                        >
                          <ArrowRight className="size-4 text-teal" aria-hidden="true" />
                          <span>Use for job analysis</span>
                        </Link>
                      </DropdownMenuItem>
                    ) : (
                      <DropdownMenuItem disabled>
                        <ArrowRight className="size-4 text-muted" aria-hidden="true" />
                        <span>Use for job analysis (unavailable)</span>
                      </DropdownMenuItem>
                    )}
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onSelect={() => onRename(item)}>
                      <Pencil className="size-4 text-muted" aria-hidden="true" />
                      <span>Rename</span>
                    </DropdownMenuItem>
                    <DropdownMenuItem destructive onSelect={() => onDelete(item)}>
                      <Trash2 className="size-4" aria-hidden="true" />
                      <span>Delete</span>
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
