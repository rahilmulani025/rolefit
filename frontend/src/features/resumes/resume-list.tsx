"use client";

import { ArrowRight, FileText, MoreHorizontal, Trash2 } from "lucide-react";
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
import { StatusIndicator } from "@/components/ui/status-indicator";

export type LocalResumeItem = {
  id: string;
  name: string;
  extension: "PDF" | "DOCX";
  sizeLabel: string;
  selectedDateLabel: string;
};

export function ResumeList({
  items,
  onRemove,
}: {
  items: LocalResumeItem[];
  onRemove: (id: string) => void;
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <div className="border-b border-line bg-canvas/60 px-4 py-3 sm:px-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-semibold tracking-wide text-navy uppercase">
            Staged local resumes ({items.length})
          </p>
          <StatusIndicator tone="warning" label="Local preview only · Not uploaded to server" />
        </div>
      </div>

      <ul className="divide-y divide-line">
        {items.map((item) => (
          <li
            key={item.id}
            className="flex flex-col justify-between gap-3 px-4 py-4 sm:flex-row sm:items-center sm:px-5"
          >
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-teal-soft text-teal-hover">
                <FileText className="size-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="truncate text-sm font-semibold text-navy">{item.name}</p>
                  <Badge tone="teal">{item.extension}</Badge>
                </div>
                <p className="mt-0.5 text-xs text-muted">
                  {item.sizeLabel} · Selected {item.selectedDateLabel}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 self-end sm:self-center">
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="outline"
                    size="sm"
                    aria-label={`Actions for ${item.name}`}
                    rightIcon={<MoreHorizontal className="size-4" />}
                  >
                    Actions
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuLabel>Local file actions</DropdownMenuLabel>
                  <DropdownMenuItem asChild>
                    <Link href="/analysis/new" className="flex items-center gap-2">
                      <ArrowRight className="size-4 text-teal" aria-hidden="true" />
                      <span>Use in new analysis</span>
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem destructive onSelect={() => onRemove(item.id)}>
                    <Trash2 className="size-4" aria-hidden="true" />
                    <span>Remove from local list</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
