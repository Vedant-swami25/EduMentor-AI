"use client";

/* ============================================
   EduMentorAI — Voice Conversation Controls
   Student-facing microphone capture & playback:
   - Click Mic to record -> Stop to transcribe locally
   - Clear listening / processing / speaking states
   - Interrupt/stop playback cleanly
   - Releases microphone tracks & object URLs on unmount
   - Zero internal AI provider or model names exposed
   ============================================ */

import { useEffect, useRef, useState } from "react";
import { transcribeAudioBlob } from "@/lib/api/media";
import type { LanguageCode } from "@/lib/api/teaching";

interface Props {
  language: LanguageCode;
  disabled?: boolean;
  onTranscribed: (text: string, detectedLanguage: string) => void;
  onError: (message: string) => void;
  isSpeaking?: boolean;
  onStopSpeaking?: () => void;
}

type VoiceState = "idle" | "recording" | "processing";

const MAX_RECORDING_SECONDS = 120;

export default function VoiceConversationControls({
  language,
  disabled = false,
  onTranscribed,
  onError,
  isSpeaking = false,
  onStopSpeaking,
}: Props) {
  const [state, setState] = useState<VoiceState>("idle");
  const [elapsedSec, setElapsedSec] = useState(0);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const cancelledRef = useRef(false);
  const busyRef = useRef(false);

  function cleanupStream() {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    recorderRef.current = null;
    chunksRef.current = [];
    setElapsedSec(0);
  }

  useEffect(() => {
    return () => {
      cancelledRef.current = true;
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        try {
          recorderRef.current.stop();
        } catch {
          // ignore
        }
      }
      cleanupStream();
    };
  }, []);

  async function startRecording() {
    if (disabled || busyRef.current || state !== "idle") return;
    if (isSpeaking && onStopSpeaking) {
      onStopSpeaking();
    }
    if (
      typeof window === "undefined" ||
      !navigator.mediaDevices ||
      typeof MediaRecorder === "undefined"
    ) {
      onError("Voice recording is not supported in this browser. You can type your question instead.");
      return;
    }

    cancelledRef.current = false;
    chunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const mimeCandidates = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ];
      const chosenMime = mimeCandidates.find((m) => MediaRecorder.isTypeSupported(m));
      const recorder = chosenMime
        ? new MediaRecorder(stream, { mimeType: chosenMime })
        : new MediaRecorder(stream);

      recorderRef.current = recorder;

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          chunksRef.current.push(ev.data);
        }
      };

      recorder.onstop = async () => {
        const mime = recorder.mimeType || chosenMime || "audio/webm";
        const recordedChunks = [...chunksRef.current];
        const wasCancelled = cancelledRef.current;
        cleanupStream();

        if (wasCancelled) {
          setState("idle");
          return;
        }

        const blob = new Blob(recordedChunks, { type: mime });
        if (blob.size < 128) {
          setState("idle");
          onError("Recording was too short. Please hold or speak for a moment and try again.");
          return;
        }

        busyRef.current = true;
        setState("processing");
        try {
          const result = await transcribeAudioBlob(blob, language);
          if (result.is_silent || !result.text.trim()) {
            onError("We couldn't hear speech clearly. Please try again or type your question.");
          } else {
            onTranscribed(result.text.trim(), result.language);
          }
        } catch (err) {
          onError(
            err instanceof Error
              ? err.message
              : "Could not process your recording. Please try typing your question."
          );
        } finally {
          busyRef.current = false;
          setState("idle");
        }
      };

      recorder.start(250);
      setState("recording");
      setElapsedSec(0);
      timerRef.current = window.setInterval(() => {
        setElapsedSec((prev) => {
          const next = prev + 1;
          if (next >= MAX_RECORDING_SECONDS) {
            stopRecording();
          }
          return next;
        });
      }, 1000);
    } catch (err) {
      cleanupStream();
      setState("idle");
      if (err instanceof DOMException && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError")) {
        onError("Microphone permission was denied. Allow mic access in your browser or type your question.");
      } else {
        onError("Could not start the microphone. You can still type your question below.");
      }
    }
  }

  function stopRecording() {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
  }

  function cancelRecording() {
    cancelledRef.current = true;
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    } else {
      cleanupStream();
      setState("idle");
    }
  }

  const mm = String(Math.floor(elapsedSec / 60)).padStart(2, "0");
  const ss = String(elapsedSec % 60).padStart(2, "0");

  return (
    <div className="flex items-center gap-2">
      {state === "idle" && (
        <button
          type="button"
          onClick={startRecording}
          disabled={disabled}
          aria-label="Ask with voice"
          title="Ask with voice"
          className="px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-xs font-semibold text-surface-700 dark:text-surface-200 hover:border-primary-400 hover:text-primary-600 dark:hover:text-primary-400 transition-colors cursor-pointer disabled:opacity-50 whitespace-nowrap"
        >
          Mic
        </button>
      )}

      {state === "recording" && (
        <>
          <button
            type="button"
            onClick={stopRecording}
            aria-label="Stop recording and send"
            className="px-3 py-2 rounded-xl bg-danger-600 hover:bg-danger-700 text-white text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap"
          >
            Stop ({mm}:{ss})
          </button>
          <button
            type="button"
            onClick={cancelRecording}
            aria-label="Cancel recording"
            className="px-2.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 text-xs text-surface-600 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-800 cursor-pointer"
          >
            Cancel
          </button>
        </>
      )}

      {state === "processing" && (
        <span className="px-3 py-2 rounded-xl border border-primary-300 dark:border-primary-700 bg-primary-50 dark:bg-primary-950/60 text-xs font-semibold text-primary-700 dark:text-primary-300 whitespace-nowrap">
          Listening...
        </span>
      )}

      {isSpeaking && onStopSpeaking && (
        <button
          type="button"
          onClick={onStopSpeaking}
          aria-label="Stop audio playback"
          className="px-3 py-2 rounded-xl border border-warning-400 bg-warning-50 dark:bg-warning-950/60 text-xs font-semibold text-warning-800 dark:text-warning-200 cursor-pointer whitespace-nowrap"
        >
          Stop Audio
        </button>
      )}
    </div>
  );
}
