"use client";

import { useEffect, useState } from "react";
import { getHealth } from "@/services/system";

export type BackendStatus = "loading" | "available" | "unavailable" | "timeout";

const timeoutMs = 5000;

export function useBackendStatus() {
  const [status, setStatus] = useState<BackendStatus>("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setStatus("timeout");
      controller.abort();
    }, timeoutMs);

    void getHealth(controller.signal).then(
      () => {
        if (!controller.signal.aborted) setStatus("available");
      },
      () => {
        if (!controller.signal.aborted) setStatus("unavailable");
      },
    ).finally(() => window.clearTimeout(timer));

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [attempt]);

  function retry() {
    setStatus("loading");
    setAttempt((previous) => previous + 1);
  }

  return { status, retry };
}
