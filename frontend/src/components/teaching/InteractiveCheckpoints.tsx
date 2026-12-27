"use client";

/* ============================================
   EduMentorAI — Phase 4 Interactive Checkpoints
   TEACH -> ASK -> EVALUATE -> MISCONCEPTION ->
   ADAPTIVE RECOVERY (max 3 attempts) -> UPDATE STATE
   ============================================ */

import { useState } from "react";
import Button from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import {
  generateCheckpoints,
  submitCheckpointAnswer,
  submitRecoveryAnswer,
  type Checkpoint,
  type CheckpointSubmitResult,
  type RecoveryAttemptView,
} from "@/lib/api/learning";
import type { LanguageCode } from "@/lib/api/teaching";

interface Props {
  lessonId: string;
  language: LanguageCode;
}

export default function InteractiveCheckpoints({ lessonId, language }: Props) {
  const { addToast } = useToast();
  const [checkpoints, setCheckpoints] = useState<Checkpoint[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const [answer, setAnswer] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<CheckpointSubmitResult | null>(null);

  const [recovery, setRecovery] = useState<RecoveryAttemptView | null>(null);
  const [recoveryAnswer, setRecoveryAnswer] = useState("");
  const [recoverySummary, setRecoverySummary] = useState<string | null>(null);
  const [recoveryPrereq, setRecoveryPrereq] = useState<string | null>(null);
  const [recoveryStatus, setRecoveryStatus] = useState<string | null>(null);

  async function handleLoadCheckpoints() {
    setLoading(true);
    try {
      const list = await generateCheckpoints(lessonId);
      setCheckpoints(list);
      setActiveIdx(0);
      setResult(null);
      setRecovery(null);
      setAnswer("");
      addToast("success", `${list.length} interactive checkpoint(s) ready.`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to load checkpoints.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit() {
    const cp = checkpoints[activeIdx];
    if (!cp) return;
    setSubmitting(true);
    setRecoverySummary(null);
    setRecoveryPrereq(null);
    try {
      const res = await submitCheckpointAnswer({
        checkpoint_id: cp.id,
        answer_text: answer,
        language,
      });
      setResult(res);
      setRecovery(res.recovery || null);
      setRecoveryStatus(res.recovery?.status || null);
      setRecoveryAnswer("");
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Could not evaluate answer.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmitRecovery() {
    if (!recovery || !recoveryAnswer.trim()) return;
    setSubmitting(true);
    try {
      const res = await submitRecoveryAnswer({
        session_id: recovery.session_id,
        attempt_id: recovery.attempt_id,
        student_answer: recoveryAnswer.trim(),
        language,
      });
      setRecoveryStatus(res.status);
      setRecoverySummary(res.summary || null);
      setRecoveryPrereq(res.prerequisite_recommendation || null);
      setRecovery(res.next_recovery || null);
      setRecoveryAnswer("");
      addToast(
        res.status === "resolved" ? "success" : "info",
        res.evaluation.feedback
      );
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Recovery evaluation failed.");
    } finally {
      setSubmitting(false);
    }
  }

  const cp = checkpoints[activeIdx];

  return (
    <section className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-8 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 dark:border-surface-800 pb-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-primary-600 dark:text-primary-400">
            Phase 4 · Interactive Checkpoints
          </p>
          <h3 className="text-xl font-bold text-surface-900 dark:text-white mt-1">
            Verify Your Understanding
          </h3>
          <p className="text-xs text-surface-500 dark:text-surface-400">
            Answer checks with supportive feedback, misconception hints &amp; up to 3 alternative explanations.
          </p>
        </div>
        <Button variant="outline" size="sm" isLoading={loading} onClick={handleLoadCheckpoints}>
          {checkpoints.length > 0 ? "Refresh Checkpoints" : "Start Checkpoints"}
        </Button>
      </div>

      {cp && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-surface-500">
            <span>
              Checkpoint {activeIdx + 1} of {checkpoints.length} ·{" "}
              <strong className="text-surface-800 dark:text-surface-200">{cp.concept_label}</strong>
            </span>
            <span>
              {cp.question_type} · {cp.difficulty} · {cp.max_marks} mark(s)
              {cp.timestamp_sec != null ? ` · Pause @ ${Math.round(cp.timestamp_sec)}s` : ""}
            </span>
          </div>

          <p className="text-base font-semibold text-surface-900 dark:text-white">{cp.question}</p>

          {cp.options_json.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {cp.options_json.map((opt) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => setAnswer(opt)}
                  className={`p-3 rounded-xl border-2 text-left text-sm transition-all cursor-pointer ${
                    answer === opt
                      ? "border-primary-500 bg-primary-50 dark:bg-primary-950/60"
                      : "border-surface-200 dark:border-surface-800 hover:border-primary-300"
                  }`}
                >
                  {opt}
                </button>
              ))}
            </div>
          ) : (
            <textarea
              rows={3}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Write your answer in English, Hindi, or Hinglish…"
              className="w-full px-3.5 py-2.5 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          )}

          <div className="flex flex-wrap gap-2">
            <Button variant="primary" isLoading={submitting} onClick={handleSubmit}>
              Submit Answer
            </Button>
            {activeIdx + 1 < checkpoints.length && (
              <Button
                variant="ghost"
                onClick={() => {
                  setActiveIdx((i) => i + 1);
                  setAnswer("");
                  setResult(null);
                  setRecovery(null);
                  setRecoverySummary(null);
                }}
              >
                Next Checkpoint
              </Button>
            )}
          </div>

          {result && (
            <div
              className={`p-4 rounded-2xl border text-sm space-y-2 ${
                result.evaluation.correctness_status === "correct"
                  ? "bg-accent-50 dark:bg-accent-950/40 border-accent-200 dark:border-accent-800"
                  : "bg-warning-50 dark:bg-warning-950/40 border-warning-200 dark:border-warning-800"
              }`}
            >
              <div className="flex items-center justify-between text-xs font-semibold">
                <span className="uppercase">{result.evaluation.correctness_status}</span>
                <span>
                  Score: {result.evaluation.score}/{result.evaluation.max_score} · Attempt #{result.attempt_number}
                </span>
              </div>
              <p>{result.evaluation.feedback}</p>
              {result.evaluation.missing_concepts.length > 0 && (
                <p className="text-xs text-surface-600 dark:text-surface-400">
                  Missing ideas: {result.evaluation.missing_concepts.join(", ")}
                </p>
              )}
              {result.misconception && (
                <div className="mt-2 pt-2 border-t border-surface-200 dark:border-surface-700 text-xs space-y-1">
                  <p className="font-semibold">
                    Possible Misconception ({result.misconception.confidence_level} confidence)
                  </p>
                  <p>{result.misconception.description}</p>
                  {result.misconception.clarifying_question && (
                    <p className="italic text-primary-700 dark:text-primary-300">
                      Clarifying question: {result.misconception.clarifying_question}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}

          {recovery && (
            <div className="p-5 rounded-2xl border-2 border-primary-300 dark:border-primary-800 bg-primary-50/50 dark:bg-primary-950/30 space-y-3">
              <div className="flex items-center justify-between text-xs font-semibold text-primary-700 dark:text-primary-300">
                <span>
                  Adaptive Recovery · {recovery.strategy.replace(/_/g, " ")}
                </span>
                <span>
                  Attempt {recovery.attempt_number}/{recovery.max_attempts}
                </span>
              </div>
              <p className="text-sm">{recovery.alternative_explanation}</p>
              <p className="text-sm font-semibold">{recovery.recovery_question}</p>
              <textarea
                rows={2}
                value={recoveryAnswer}
                onChange={(e) => setRecoveryAnswer(e.target.value)}
                placeholder="Try answering with this new explanation…"
                className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm resize-none"
              />
              <Button variant="primary" size="sm" isLoading={submitting} onClick={handleSubmitRecovery}>
                Check Recovery Answer
              </Button>
            </div>
          )}

          {recoverySummary && (
            <div className="p-4 rounded-xl bg-surface-100 dark:bg-surface-950 text-xs space-y-1">
              <p className="font-semibold uppercase text-surface-700 dark:text-surface-200">
                Recovery Status: {recoveryStatus}
              </p>
              <p>{recoverySummary}</p>
              {recoveryPrereq && (
                <p className="text-primary-700 dark:text-primary-300">{recoveryPrereq}</p>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
