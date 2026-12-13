import assert from "node:assert/strict";
import test from "node:test";
import { createInterviewSession, submitInterviewAnswer } from "@/services/interviews";
import { formatSpeechError, getSpeechCapabilities, transcribeInterviewAudio } from "@/services/speech";

process.env.NEXT_PUBLIC_API_BASE_URL ??= "http://127.0.0.1:8000";

test("getSpeechCapabilities fetches capability metadata", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input) => {
    assert.ok(String(input).endsWith("/api/v1/speech/capabilities"));
    return new Response(
      JSON.stringify({
        enabled: true,
        provider: "groq",
        model: "whisper-large-v3-turbo",
        max_audio_mb: 10,
        max_duration_seconds: 180,
        supported_formats: ["webm", "ogg", "wav"],
        disclosure: "Audio is not stored after transcription.",
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  };
  try {
    const caps = await getSpeechCapabilities("tok_123");
    assert.equal(caps.enabled, true);
    assert.equal(caps.model, "whisper-large-v3-turbo");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("transcribeInterviewAudio sends multipart FormData with consent", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input, init) => {
    assert.ok(String(input).includes("/interview-sessions/s1/questions/q1/transcribe"));
    assert.equal(init?.method, "POST");
    assert.ok(init?.body instanceof FormData);
    assert.equal(init.body.get("consent_external_audio"), "true");
    return new Response(
      JSON.stringify({
        transcript: "PostgreSQL uses MVCC and B-tree indexes.",
        detected_language: "en",
        audio_duration_seconds: 4.2,
        provider: "groq",
        model: "whisper-large-v3-turbo",
        latency_ms: 190,
        warnings: [],
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  };
  try {
    const res = await transcribeInterviewAudio("tok_123", "s1", "q1", {
      audioBlob: new Blob(["RIFF"], { type: "audio/wav" }),
      filename: "answer.wav",
      consentExternalAudio: true,
      durationSeconds: 4.2,
    });
    assert.equal(res.transcript, "PostgreSQL uses MVCC and B-tree indexes.");
    assert.equal(res.provider, "groq");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("createInterviewSession supports resume_profile, focus_topic, adaptive, and voice_preferences", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (_input, init) => {
    const body = JSON.parse(String(init?.body));
    assert.equal(body.context_type, "resume_profile");
    assert.equal(body.candidate_profile_id, "cp-1");
    assert.equal(body.focus_topic, "PostgreSQL Indexing");
    assert.equal(body.difficulty, "adaptive");
    assert.equal(body.adaptive_difficulty_consent, true);
    assert.equal(body.voice_preferences.input_mode, "voice");
    return new Response(JSON.stringify({ id: "sess-1", questions: [] }), {
      status: 201,
      headers: { "Content-Type": "application/json" },
    });
  };
  try {
    const res = await createInterviewSession("tok_123", {
      context_type: "resume_profile",
      candidate_profile_id: "cp-1",
      focus_topic: "PostgreSQL Indexing",
      interview_type: "technical",
      difficulty: "adaptive",
      primary_question_count: 5,
      practice_mode: "self_paced",
      adaptive_followups_enabled: true,
      adaptive_difficulty_consent: true,
      voice_preferences: {
        input_mode: "voice",
        read_questions_aloud: true,
        speech_language: "en-US",
        speech_rate: 1.0,
        require_transcript_review: true,
      },
      external_processing_consent: true,
    });
    assert.equal(res.id, "sess-1");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("submitInterviewAnswer forwards voice provenance metadata", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (_input, init) => {
    const body = JSON.parse(String(init?.body));
    assert.equal(body.input_mode, "voice_transcribed_edited");
    assert.equal(body.input_metadata.transcription_provider, "groq");
    assert.equal(body.input_metadata.transcript_edited, true);
    return new Response(JSON.stringify({ id: "sess-1", questions: [] }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };
  try {
    const res = await submitInterviewAnswer("tok_123", "sess-1", "q-1", {
      answer_text: "Edited transcript answer",
      input_mode: "voice_transcribed_edited",
      input_metadata: {
        transcription_provider: "groq",
        transcription_model: "whisper-large-v3-turbo",
        audio_duration_seconds: 5.0,
        transcript_edited: true,
      },
    });
    assert.equal(res.id, "sess-1");
    assert.match(formatSpeechError(new Error("Mic denied")), /Mic denied/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
