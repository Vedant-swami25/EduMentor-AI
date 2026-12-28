"use client";

/* ============================================
   EduMentorAI — Persistent Lesson Follow-Up Chat
   Supports doubt clarification, simpler explanations,
   worked examples, practice questions & summaries.
   Preserves the student's question on error for easy retry.
   ============================================ */

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import VoiceConversationControls from "@/components/teaching/VoiceConversationControls";
import { fetchAuthenticatedMediaBlobUrl, previewTTSVoice } from "@/lib/api/media";
import {
  listLessonMessages,
  sendLessonMessage,
  type AnswerSource,
  type LanguageCode,
  type LessonMessage,
} from "@/lib/api/teaching";

interface Props {
  lessonId: string;
  language: LanguageCode;
  answerSource: AnswerSource;
  hasDocument: boolean;
  formatError: (raw: string | null | undefined, fallback: string, code?: string | null) => string;
}

const QUICK_PROMPTS = [
  "I still don't understand. Explain this in simpler words.",
  "Give me a step-by-step example.",
  "Give me one practice question.",
  "Summarize this topic in short points.",
];

export default function LessonConversationPanel({
  lessonId,
  language,
  answerSource,
  hasDocument,
  formatError,
}: Props) {
  const [messages, setMessages] = useState<LessonMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(null);
  const [loadingAudioId, setLoadingAudioId] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);

  function stopPlayback() {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    setSpeakingMessageId(null);
  }

  useEffect(() => {
    return () => {
      stopPlayback();
    };
  }, []);

  async function handleSpeakMessage(msg: LessonMessage) {
    if (speakingMessageId === msg.id) {
      stopPlayback();
      return;
    }
    stopPlayback();
    setLoadingAudioId(msg.id);
    setError(null);
    try {
      const snippet = msg.content.trim().slice(0, 300);
      const asset = await previewTTSVoice({
        text: snippet,
        language,
        voice_id: "charvi",
      });
      const blobUrl = await fetchAuthenticatedMediaBlobUrl(
        `/api/v1/teaching/media/audio/${asset.id}`
      );
      audioUrlRef.current = blobUrl;
      const audio = new Audio(blobUrl);
      audioRef.current = audio;
      setSpeakingMessageId(msg.id);
      audio.onended = () => stopPlayback();
      audio.onerror = () => {
        stopPlayback();
        setError("Could not play voice explanation right now.");
      };
      await audio.play();
    } catch {
      stopPlayback();
      setError("Voice playback is unavailable right now. You can continue reading above.");
    } finally {
      setLoadingAudioId(null);
    }
  }

  useEffect(() => {
    let cancelled = false;
    listLessonMessages(lessonId)
      .then((rows) => {
        if (!cancelled) setMessages(rows);
      })
      .catch(() => {
        // Non-blocking initial load
      });
    return () => {
      cancelled = true;
    };
  }, [lessonId]);

  async function handleSend(overrideText?: string) {
    const text = (overrideText ?? input).trim();
    if (!text) return;
    setSending(true);
    setError(null);
    if (!overrideText) setInput("");

    try {
      const res = await sendLessonMessage(lessonId, {
        message: text,
        answer_source: hasDocument ? answerSource : "general_knowledge",
        language,
      });
      if (!res.success || !res.data.teacher_message) {
        // Preserve the student's question so they can retry cleanly
        setInput(text);
        if (res.error_code) {
          console.warn("Follow-up reply failed with category:", res.error_code);
        }
        setError(
          formatError(
            res.error,
            "We couldn't answer your follow-up question right now. Your question is kept below so you can try again.",
            res.error_code
          )
        );
        return;
      }
      const rows = await listLessonMessages(lessonId);
      setMessages(rows);
    } catch (err) {
      setInput(text);
      setError(
        formatError(
          err instanceof Error ? err.message : null,
          "We couldn't send your follow-up question right now. Please try again."
        )
      );
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-8 space-y-4">
      <div className="border-b border-surface-200 dark:border-surface-800 pb-3">
        <p className="text-xs font-semibold uppercase tracking-wider text-primary-600 dark:text-primary-400">
          Follow-Up Questions &amp; Doubt Clarification
        </p>
        <h3 className="text-xl font-bold text-surface-900 dark:text-white mt-0.5">
          Ask Your Teacher Anything About This Lesson
        </h3>
        <p className="text-xs text-surface-500 dark:text-surface-400">
          Ask a doubt, request a simpler explanation, get an extra example, or ask for a recap.
        </p>
      </div>

      {/* Quick Prompts */}
      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={sending}
            onClick={() => handleSend(q)}
            className="px-3 py-1.5 rounded-full text-xs border border-surface-300 dark:border-surface-700 text-surface-700 dark:text-surface-200 hover:border-primary-400 hover:text-primary-600 dark:hover:text-primary-400 transition-colors cursor-pointer disabled:opacity-60"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Messages */}
      {messages.length > 0 && (
        <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`p-4 rounded-2xl text-sm space-y-2 ${
                m.role === "student"
                  ? "bg-primary-50 dark:bg-primary-950/50 border border-primary-200 dark:border-primary-800 ml-4 sm:ml-12"
                  : "bg-surface-50 dark:bg-surface-950 border border-surface-200 dark:border-surface-800 mr-4 sm:mr-12"
              }`}
            >
              <div className="flex items-center justify-between text-[11px] font-semibold text-surface-500">
                <span>{m.role === "student" ? "You" : "Teacher"}</span>
                {m.role === "teacher" && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={loadingAudioId === m.id}
                      onClick={() => handleSpeakMessage(m)}
                      className="px-2 py-0.5 rounded-lg border border-surface-300 dark:border-surface-700 text-[10px] hover:border-primary-400 hover:text-primary-600 dark:hover:text-primary-400 cursor-pointer disabled:opacity-50"
                    >
                      {loadingAudioId === m.id
                        ? "Preparing..."
                        : speakingMessageId === m.id
                        ? "Stop"
                        : "Listen"}
                    </button>
                    <span>
                      {m.grounded ? "Document-grounded" : "General explanation"}
                    </span>
                  </div>
                )}
              </div>
              <p className="whitespace-pre-wrap text-surface-900 dark:text-surface-100 leading-relaxed">
                {m.content}
              </p>
              {m.sources_json && m.sources_json.length > 0 && (
                <div className="pt-2 border-t border-surface-200 dark:border-surface-800 flex flex-wrap gap-1.5">
                  {m.sources_json.map((s) => (
                    <span
                      key={`${m.id}-${s.source_number}`}
                      className="px-2 py-0.5 rounded-lg text-[10px] bg-white dark:bg-surface-900 border border-surface-200 dark:border-surface-700 text-surface-600 dark:text-surface-300"
                    >
                      [Source {s.source_number}] p.{s.page_number}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="p-3 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-700/40 text-xs text-danger-600 dark:text-danger-400"
        >
          {error}
        </div>
      )}

      {/* Composer */}
      <div className="flex flex-col sm:flex-row gap-2.5">
        <textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a follow-up doubt about this topic or use the mic…"
          className="flex-1 px-3.5 py-2.5 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white placeholder:text-surface-400 focus:outline-none focus:ring-2 focus:ring-primary-500 resize-none"
        />
        <div className="flex items-center gap-2 sm:self-end">
          <VoiceConversationControls
            language={language}
            disabled={sending}
            isSpeaking={Boolean(speakingMessageId)}
            onStopSpeaking={stopPlayback}
            onTranscribed={(transcript) => {
              setInput(transcript);
              setError(null);
            }}
            onError={(msg) => setError(msg)}
          />
          <Button
            variant="primary"
            isLoading={sending}
            disabled={!input.trim()}
            onClick={() => handleSend()}
          >
            Ask
          </Button>
        </div>
      </div>
    </section>
  );
}
