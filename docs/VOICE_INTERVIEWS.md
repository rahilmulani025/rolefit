# RoleFit Voice Interviews Architecture

## Overview
RoleFit supports accessible voice-assisted mock interviews using browser-native media APIs (`getUserMedia`, `MediaRecorder`, and `SpeechSynthesis`) paired with server-side speech-to-text transcription via the configured Groq Whisper model (`whisper-large-v3-turbo`).

## Audio Recording & Microphone Lifecycle
- **Component:** `frontend/src/features/interviews/voice-recorder.tsx`
- **Permission trigger:** `navigator.mediaDevices.getUserMedia({ audio: true })` is invoked only after explicit user action (**Start recording**).
- **Format negotiation:** `MediaRecorder.isTypeSupported` selects the best available container in priority order: `audio/webm;codecs=opus`, `audio/webm`, `audio/ogg;codecs=opus`, `audio/mp4`, `audio/wav`.
- **Resource cleanup:** All `MediaStreamTrack` instances, `MediaRecorder`, `AudioContext`, timers, and temporary `URL.createObjectURL` blobs are released on stop, cancel, question switch, or unmount.
- **Fallback:** Text input remains fully functional if `getUserMedia`, `MediaRecorder`, or a secure HTTPS/localhost context is unavailable.

## Speech-to-Text Transcription & Privacy
- **Backend service:** `backend/app/services/speech/` (`schemas.py`, `audio_validation.py`, `base.py`, `groq_transcriber.py`, `transcription_service.py`)
- **Endpoints:**
  - `GET /api/v1/speech/capabilities` (`Cache-Control: private, no-store`)
  - `POST /api/v1/interview-sessions/{session_id}/questions/{question_id}/transcribe` (`Cache-Control: private, no-store`)
- **Validation:** Container magic bytes are verified server-side (`webm`, `ogg`, `wav`, `mp4`, `mp3`), max upload size is bounded (`STT_MAX_AUDIO_MB=10`), and max duration is bounded (`STT_MAX_DURATION_SECONDS=180`, with WAV header duration parsing).
- **Privacy:** Explicit `consent_external_audio` is required before transmission. Raw audio is processed in memory and never persisted to disk, database, or Supabase Storage. Only user-reviewed and confirmed text is saved via existing answer APIs with non-sensitive `input_mode` (`typed`, `voice_transcribed`, `voice_transcribed_edited`) and `input_metadata`.

## Text-to-Speech (Question Playback)
- **Component:** `frontend/src/features/interviews/question-speaker.tsx`
- Uses browser `window.speechSynthesis` with voice selection, playback speed (`0.85x`, `1.0x`, `1.2x`), optional auto-read, and automatic cancellation on question switch or unmount.
