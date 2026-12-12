"use client";

import { useBackendStatus, type BackendStatus } from "@/hooks/use-backend-status";

const statusLabels: Record<BackendStatus, string> = {
  loading: "Checking backend connection…",
  available: "Backend available",
  unavailable: "Backend unavailable",
  timeout: "Backend connection timed out",
};

export function BackendStatusIndicator() {
  const { status, retry } = useBackendStatus();

  return (
    <div className="mt-8 flex min-h-12 flex-wrap items-center gap-x-5 gap-y-2 border-t border-line pt-4">
      <p role="status" className="flex items-center gap-2 text-sm font-medium">
        <span
          aria-hidden="true"
          className={`size-2 rounded-full ${
            status === "available" ? "bg-success" : status === "loading" ? "bg-muted" : "bg-warning"
          }`}
        />
        {statusLabels[status]}
      </p>
      <button
        className="cursor-pointer rounded text-sm font-semibold text-navy underline underline-offset-4 hover:no-underline disabled:cursor-default disabled:opacity-50"
        type="button"
        disabled={status === "loading"}
        onClick={retry}
      >
        Recheck connection
      </button>
    </div>
  );
}
