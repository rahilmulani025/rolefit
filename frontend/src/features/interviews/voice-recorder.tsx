"use client";

import { AlertTriangle, Check, Mic, RotateCcw, Square, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { getClientAccessToken } from "@/lib/auth/session-token";
import {
  formatSpeechError,
  transcribeInterviewAudio,
  type SpeechCapabilities,
  type TranscriptionResult,
} from "@/services/speech";

const CANDIDATE_MIME_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/ogg;codecs=opus",
  "audio/mp4",
  "audio/wav",
] as const;

export function pickSupportedAudioMimeType(): string {
  if (typeof window === "undefined" || typeof window.MediaRecorder === "undefined") {
    return "";
  }
  if (typeof window.MediaRecorder.isTypeSupported !== "function") {
    return "";
  }
  for (const mime of CANDIDATE_MIME_TYPES) {
    if (window.MediaRecorder.isTypeSupported(mime)) {
      return mime;
    }
  }
  return "";
}

export function extensionForMimeType(mime: string): string {
  if (mime.includes("ogg")) return "ogg";
  if (mime.includes("mp4")) return "mp4";
  if (mime.includes("wav")) return "wav";
  return "webm";
}

export function mapMicrophoneError(err: unknown): string {
  if (err instanceof DOMException) {
    if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
      return "Microphone access was denied. Allow microphone permissions in your browser or switch to text mode.";
    }
    if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
      return "No microphone was detected. Connect a microphone or switch to text mode.";
    }
    if (err.name === "NotReadableError" || err.name === "TrackStartError") {
      return "Your microphone is busy or unavailable. Close other apps using it or switch to text mode.";
    }
  }
  if (err instanceof Error && err.message) return err.message;
  return "Unable to access microphone. You can continue typing your answer in text mode.";
}

function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function emptySubscribe() {
  return () => {};
}

function getRecordingSupportSnapshot(): boolean {
  return (
    typeof window !== "undefined" &&
    window.isSecureContext &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof window.MediaRecorder !== "undefined"
  );
}

export function VoiceRecorder({
  sessionId,
  questionId,
  capabilities,
  existingDraftText,
  disabled = false,
  isSpeakingQuestion = false,
  onApplyTranscript,
}: {
  sessionId: string;
  questionId: string;
  capabilities: SpeechCapabilities | null;
  existingDraftText: string;
  disabled?: boolean;
  isSpeakingQuestion?: boolean;
  onApplyTranscript: (params: {
    transcript: string;
    replaceExisting: boolean;
    metadata: {
      transcription_provider: string;
      transcription_model: string;
      audio_duration_seconds: number | null;
      transcript_edited: boolean;
    };
  }) => void;
}) {
  const supported = useSyncExternalStore(
    emptySubscribe,
    getRecordingSupportSnapshot,
    () => true,
  );
  const [recording, setRecording] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [amplitude, setAmplitude] = useState(0);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [recordedMime, setRecordedMime] = useState("audio/webm");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [consentAudio, setConsentAudio] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [transcription, setTranscription] = useState<TranscriptionResult | null>(null);
  const [editableTranscript, setEditableTranscript] = useState("");
  const [confirmReplaceOpen, setConfirmReplaceOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const rafRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);

  const stopMediaResources = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      try {
        mediaRecorderRef.current.stop();
      } catch {
        // Ignore stop errors during cleanup
      }
    }
    mediaRecorderRef.current = null;
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => undefined);
      audioCtxRef.current = null;
    }
    setAmplitude(0);
    setRecording(false);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
      if (rafRef.current !== null) window.cancelAnimationFrame(rafRef.current);
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        try {
          mediaRecorderRef.current.stop();
        } catch {
          // Ignore stop errors during cleanup
        }
      }
      if (streamRef.current) {
        for (const track of streamRef.current.getTracks()) track.stop();
      }
      if (audioCtxRef.current) {
        void audioCtxRef.current.close().catch(() => undefined);
      }
    };
  }, []);

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  const maxDuration = capabilities?.max_duration_seconds ?? 180;
  const maxAudioMb = capabilities?.max_audio_mb ?? 10;

  async function handleStartRecording() {
    setError(null);
    if (!supported) {
      setError("Audio recording is not supported in this browser context. Use text mode instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mime = pickSupportedAudioMimeType();
      const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
      const effectiveMime = recorder.mimeType || mime || "audio/webm";
      setRecordedMime(effectiveMime);
      chunksRef.current = [];
      mediaRecorderRef.current = recorder;

      // Live audio amplitude meter
      try {
        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (AudioCtx) {
          const ctx = new AudioCtx();
          audioCtxRef.current = ctx;
          const src = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256;
          src.connect(analyser);
          const data = new Uint8Array(analyser.frequencyBinCount);
          const tick = () => {
            analyser.getByteFrequencyData(data);
            const avg = data.reduce((acc, v) => acc + v, 0) / data.length;
            setAmplitude(Math.min(100, Math.round((avg / 128) * 100)));
            rafRef.current = window.requestAnimationFrame(tick);
          };
          rafRef.current = window.requestAnimationFrame(tick);
        }
      } catch {
        // Amplitude meter is optional
      }

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: effectiveMime });
        if (blob.size === 0) {
          setError("No audio was captured. Please try recording again.");
          return;
        }
        if (blob.size > maxAudioMb * 1024 * 1024) {
          setError(`Recording exceeds the ${maxAudioMb} MB limit. Record a shorter answer.`);
          return;
        }
        setRecordedBlob(blob);
        const url = URL.createObjectURL(blob);
        setAudioUrl((prev) => {
          if (prev) URL.revokeObjectURL(prev);
          return url;
        });
      };

      recorder.start(250);
      setRecording(true);
      setElapsedSeconds(0);
      setRecordedBlob(null);
      setTranscription(null);
      setEditableTranscript("");

      timerRef.current = window.setInterval(() => {
        setElapsedSeconds((prev) => {
          if (prev + 1 >= maxDuration) {
            stopMediaResources();
            return maxDuration;
          }
          return prev + 1;
        });
      }, 1000);
    } catch (err) {
      stopMediaResources();
      setError(mapMicrophoneError(err));
    }
  }

  function handleStopRecording() {
    stopMediaResources();
  }

  function handleDiscardRecording() {
    stopMediaResources();
    setRecordedBlob(null);
    setAudioUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });
    setElapsedSeconds(0);
    setTranscription(null);
    setEditableTranscript("");
    setConfirmReplaceOpen(false);
    setError(null);
  }

  async function handleTranscribe() {
    if (!recordedBlob || !consentAudio || transcribing) return;
    setTranscribing(true);
    setError(null);
    try {
      const token = await getClientAccessToken();
      const ext = extensionForMimeType(recordedMime);
      const res = await transcribeInterviewAudio(token, sessionId, questionId, {
        audioBlob: recordedBlob,
        filename: `answer.${ext}`,
        consentExternalAudio: true,
        durationSeconds: elapsedSeconds || null,
      });
      setTranscription(res);
      setEditableTranscript(res.transcript);
    } catch (err) {
      setError(formatSpeechError(err));
    } finally {
      setTranscribing(false);
    }
  }

  function commitTranscript(replaceExisting: boolean) {
    if (!transcription || !editableTranscript.trim()) return;
    const edited = editableTranscript.trim() !== transcription.transcript.trim();
    onApplyTranscript({
      transcript: editableTranscript.trim(),
      replaceExisting,
      metadata: {
        transcription_provider: transcription.provider,
        transcription_model: transcription.model,
        audio_duration_seconds: transcription.audio_duration_seconds ?? elapsedSeconds,
        transcript_edited: edited,
      },
    });
    setConfirmReplaceOpen(false);
  }

  if (!supported) {
    return (
      <div className="rounded-lg border border-line bg-canvas p-3 text-xs text-muted">
        Microphone recording is unavailable in this browser or non-HTTPS context. Continue using
        text mode below.
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-lg border border-line bg-canvas p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Mic className="size-4 text-teal" aria-hidden="true" />
          <span className="text-xs font-semibold text-navy">Voice Answer Recorder</span>
          {recording && (
            <Badge tone="warning" role="status" aria-live="polite">
              Recording {formatDuration(elapsedSeconds)} / {formatDuration(maxDuration)}
            </Badge>
          )}
        </div>
        {capabilities && (
          <span className="text-xs text-muted">
            Max {capabilities.max_duration_seconds}s · {capabilities.max_audio_mb} MB
          </span>
        )}
      </div>

      {isSpeakingQuestion && !recording && (
        <div className="flex items-center gap-2 rounded border border-warning/30 bg-warning/5 px-3 py-2 text-xs text-navy">
          <AlertTriangle className="size-4 shrink-0 text-warning" aria-hidden="true" />
          <span>Question audio is currently playing. Stop playback before recording if needed.</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
        >
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {!recording ? (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={disabled || transcribing || (capabilities ? !capabilities.enabled : false)}
            onClick={() => void handleStartRecording()}
            leftIcon={<Mic className="size-4" />}
          >
            {recordedBlob ? "Record again" : "Start recording"}
          </Button>
        ) : (
          <Button
            type="button"
            variant="danger"
            size="sm"
            onClick={handleStopRecording}
            leftIcon={<Square className="size-4" />}
          >
            Stop recording
          </Button>
        )}

        {(recording || recordedBlob) && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleDiscardRecording}
            leftIcon={<Trash2 className="size-4" />}
          >
            Cancel / Clear
          </Button>
        )}
      </div>

      {recording && (
        <div className="space-y-1">
          <div className="h-2 w-full overflow-hidden rounded-full bg-surface">
            <div
              className="h-full bg-teal transition-all duration-75"
              style={{ width: `${Math.max(6, amplitude)}%` }}
              aria-label="Microphone input level"
            />
          </div>
          <p className="text-[11px] text-muted">
            Recording from your microphone. Audio is not saved until you transcribe and submit text.
          </p>
        </div>
      )}

      {audioUrl && recordedBlob && !recording && (
        <div className="space-y-3 rounded-md border border-line bg-surface p-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
            <span>Recorded preview ({formatDuration(elapsedSeconds)})</span>
            <span>{(recordedBlob.size / 1024).toFixed(1)} KB</span>
          </div>
          <audio controls src={audioUrl} className="w-full" />

          <label className="flex items-start gap-2 text-xs text-muted">
            <input
              type="checkbox"
              checked={consentAudio}
              onChange={(e) => setConsentAudio(e.target.checked)}
              className="mt-0.5 size-4 rounded border-line accent-teal"
            />
            <span>
              {capabilities?.disclosure ??
                "Send this audio to the configured transcription provider. RoleFit does not retain raw audio after transcription."}
            </span>
          </label>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="primary"
              size="sm"
              disabled={!consentAudio || transcribing || disabled}
              onClick={() => void handleTranscribe()}
              leftIcon={<Upload className="size-4" />}
            >
              {transcribing ? "Transcribing..." : "Transcribe audio"}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={transcribing}
              onClick={handleDiscardRecording}
              leftIcon={<RotateCcw className="size-4" />}
            >
              Discard recording
            </Button>
          </div>
        </div>
      )}

      {transcription && (
        <div className="space-y-2 rounded-md border border-teal/30 bg-surface p-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-navy">Review &amp; Edit Transcript</span>
            <span className="text-muted">
              {transcription.provider} · {transcription.model} · {transcription.latency_ms}ms
            </span>
          </div>
          {transcription.warnings.map((w) => (
            <p key={w} className="text-xs text-warning">
              {w}
            </p>
          ))}
          <Textarea
            rows={4}
            value={editableTranscript}
            onChange={(e) => setEditableTranscript(e.target.value)}
            aria-label="Editable voice transcript"
          />

          {confirmReplaceOpen ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-warning/30 bg-warning/5 p-2 text-xs">
              <span className="text-navy">
                You already have typed text in your answer. Replace it or append?
              </span>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="primary"
                  onClick={() => commitTranscript(true)}
                >
                  Replace draft
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => commitTranscript(false)}
                >
                  Append
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => setConfirmReplaceOpen(false)}
                >
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant="primary"
                disabled={!editableTranscript.trim()}
                onClick={() => {
                  if (existingDraftText.trim()) {
                    setConfirmReplaceOpen(true);
                  } else {
                    commitTranscript(true);
                  }
                }}
                leftIcon={<Check className="size-4" />}
              >
                Use transcript in answer
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  setTranscription(null);
                  setEditableTranscript("");
                }}
              >
                Clear transcript
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
