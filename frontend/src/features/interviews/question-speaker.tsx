"use client";

import { RotateCcw, Square, Volume2 } from "lucide-react";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";

export function isSpeechSynthesisSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

function emptySubscribe() {
  return () => {};
}

export function QuestionSpeaker({
  text,
  questionId,
  initialRate = 1.0,
  autoRead = false,
  onSpeakingChange,
}: {
  text: string;
  questionId: string;
  initialRate?: number;
  autoRead?: boolean;
  onSpeakingChange?: (speaking: boolean) => void;
}) {
  const supported = useSyncExternalStore(
    emptySubscribe,
    isSpeechSynthesisSupported,
    () => false,
  );
  const [speaking, setSpeaking] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>(() =>
    isSpeechSynthesisSupported() ? window.speechSynthesis.getVoices() : [],
  );
  const [selectedVoiceUri, setSelectedVoiceUri] = useState<string>("");
  const [rate, setRate] = useState<number>(initialRate);

  const stopPlayback = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
    onSpeakingChange?.(false);
  }, [onSpeakingChange]);

  useEffect(() => {
    if (!supported) return;

    const loadVoices = () => {
      const list = window.speechSynthesis.getVoices();
      setVoices(list);
      if (list.length > 0 && !selectedVoiceUri) {
        const preferred = list.find((v) => v.lang.startsWith("en")) ?? list[0];
        setSelectedVoiceUri(preferred.voiceURI);
      }
    };

    window.speechSynthesis.addEventListener?.("voiceschanged", loadVoices);
    return () => {
      window.speechSynthesis.removeEventListener?.("voiceschanged", loadVoices);
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, [selectedVoiceUri, supported]);

  const speakText = useCallback(() => {
    if (!isSpeechSynthesisSupported() || !text.trim()) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = rate;
    const voice = voices.find((v) => v.voiceURI === selectedVoiceUri);
    if (voice) utterance.voice = voice;
    utterance.onstart = () => {
      setSpeaking(true);
      onSpeakingChange?.(true);
    };
    utterance.onend = () => {
      setSpeaking(false);
      onSpeakingChange?.(false);
    };
    utterance.onerror = () => {
      setSpeaking(false);
      onSpeakingChange?.(false);
    };
    window.speechSynthesis.speak(utterance);
  }, [onSpeakingChange, rate, selectedVoiceUri, text, voices]);

  // Optionally auto-read on mount/question change
  useEffect(() => {
    if (autoRead && supported) {
      const id = window.setTimeout(() => speakText(), 150);
      return () => window.clearTimeout(id);
    }
    return undefined;
  }, [questionId, autoRead, speakText, supported]);

  if (!supported) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-canvas px-3 py-2 text-xs">
      {!speaking ? (
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={speakText}
          leftIcon={<Volume2 className="size-3.5" />}
        >
          Read question aloud
        </Button>
      ) : (
        <>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={stopPlayback}
            leftIcon={<Square className="size-3.5" />}
          >
            Stop audio
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={speakText}
            leftIcon={<RotateCcw className="size-3.5" />}
          >
            Replay
          </Button>
        </>
      )}

      <label className="flex items-center gap-1.5 text-muted">
        <span>Speed:</span>
        <select
          aria-label="Speech playback speed"
          value={rate}
          onChange={(e) => setRate(Number(e.target.value))}
          className="rounded border border-line bg-surface px-1.5 py-1 text-xs text-ink"
        >
          <option value={0.85}>0.85x</option>
          <option value={1}>1.0x</option>
          <option value={1.2}>1.2x</option>
        </select>
      </label>

      {voices.length > 0 && (
        <label className="flex items-center gap-1.5 text-muted">
          <span className="sr-only">Voice</span>
          <select
            aria-label="Speech synthesis voice"
            value={selectedVoiceUri}
            onChange={(e) => setSelectedVoiceUri(e.target.value)}
            className="max-w-[180px] truncate rounded border border-line bg-surface px-1.5 py-1 text-xs text-ink"
          >
            {voices.slice(0, 20).map((v) => (
              <option key={v.voiceURI} value={v.voiceURI}>
                {v.name} ({v.lang})
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  );
}
