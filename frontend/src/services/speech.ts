import { ApiError, apiRequest } from "@/lib/api-client";

export type SpeechCapabilities = {
  enabled: boolean;
  provider: string;
  model: string;
  max_audio_mb: number;
  max_duration_seconds: number;
  supported_formats: string[];
  disclosure: string;
};

export type TranscriptionResult = {
  transcript: string;
  detected_language: string | null;
  audio_duration_seconds: number | null;
  provider: string;
  model: string;
  latency_ms: number;
  warnings: string[];
};

export async function getSpeechCapabilities(accessToken: string): Promise<SpeechCapabilities> {
  return apiRequest(
    "/api/v1/speech/capabilities",
    (v) => v as SpeechCapabilities,
    { method: "GET", accessToken },
  );
}

export async function transcribeInterviewAudio(
  accessToken: string,
  sessionId: string,
  questionId: string,
  params: {
    audioBlob: Blob;
    filename: string;
    consentExternalAudio: boolean;
    durationSeconds?: number | null;
    language?: string | null;
  },
): Promise<TranscriptionResult> {
  const form = new FormData();
  form.append("audio", params.audioBlob, params.filename);
  form.append("consent_external_audio", String(params.consentExternalAudio));
  if (params.durationSeconds !== undefined && params.durationSeconds !== null) {
    form.append("duration_seconds", String(params.durationSeconds));
  }
  if (params.language && params.language.trim()) {
    form.append("language", params.language.trim());
  }

  return apiRequest(
    `/api/v1/interview-sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}/transcribe`,
    (v) => v as TranscriptionResult,
    { method: "POST", accessToken, formData: form, timeoutMs: 60_000 },
  );
}

export function formatSpeechError(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Speech transcription failed. Please try again or type your answer.";
}
