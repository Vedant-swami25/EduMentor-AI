"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Header from "@/components/dashboard/Header";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { useToast } from "@/components/ui/Toast";
import {
  createAssessment,
  getAssessmentResults,
  listAssessments,
  startAssessment,
  submitAssessment,
  type AssessmentRecord,
  type AssessmentResultRecord,
} from "@/lib/api/learning";

function createAttemptKey(assessmentId: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `sub-${assessmentId}-${crypto.randomUUID()}`;
  }
  return `sub-${assessmentId}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function AssessmentPage() {
  const { addToast } = useToast();
  const [assessments, setAssessments] = useState<AssessmentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [questionCount, setQuestionCount] = useState(5);
  const [marksPerQuestion, setMarksPerQuestion] = useState(2);
  const [creating, setCreating] = useState(false);

  const [active, setActive] = useState<AssessmentRecord | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<AssessmentResultRecord | null>(null);
  const submitKeyRef = useRef<string>("");

  const loadAssessments = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const rows = await listAssessments();
      setAssessments(rows);
    } catch {
      setLoadError("We couldn't load your assessments right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    listAssessments()
      .then((rows) => {
        if (!cancelled) {
          setAssessments(rows);
          setLoadError(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLoadError("We couldn't load your assessments right now. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleCreate() {
    const clean = topic.trim();
    if (!clean) {
      addToast("error", "Please enter a topic for your assessment.");
      return;
    }
    setCreating(true);
    try {
      const created = await createAssessment({
        topic: clean,
        assessment_type: "practice",
        difficulty,
        question_count: questionCount,
        marks_per_question: marksPerQuestion,
      });
      setTopic("");
      await loadAssessments();
      addToast("success", `Assessment created (${created.total_marks} marks).`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Could not create assessment.");
    } finally {
      setCreating(false);
    }
  }

  async function handleStart(a: AssessmentRecord) {
    setResult(null);
    setSubmitError(null);
    try {
      const started = await startAssessment(a.id);
      setActive(started);
      setAnswers({});
      submitKeyRef.current = createAttemptKey(started.id);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "This assessment is not unlocked yet.");
    }
  }

  async function handleViewResult(a: AssessmentRecord) {
    try {
      const rows = await getAssessmentResults(a.id);
      if (rows.length > 0) {
        setActive(null);
        setResult(rows[0]);
      } else {
        addToast("info", "No completed result found yet.");
      }
    } catch {
      addToast("error", "Could not load assessment results. Please try again.");
    }
  }

  async function handleSubmit() {
    if (!active || submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      if (!submitKeyRef.current) {
        submitKeyRef.current = createAttemptKey(active.id);
      }
      const res = await submitAssessment(active.id, {
        answers,
        idempotency_key: submitKeyRef.current,
      });
      setResult(res);
      setActive(null);
      submitKeyRef.current = "";
      await loadAssessments();
      addToast("success", `Score: ${res.percentage}%`);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "We couldn't submit your answers right now. Your answers are saved below so you can retry."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <Header title="Assessment" />
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-6xl mx-auto space-y-6 stagger-in">
        {/* Create Practice Assessment */}
        <section className="rounded-3xl glass-luxury gold-mesh-hero p-6 space-y-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
              Practice &amp; Review
            </p>
            <h2 className="font-serif text-2xl md:text-3xl font-semibold text-surface-900 dark:text-white mt-1">
              Create a Practice Assessment
            </h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
            <div className="md:col-span-2">
              <Input
                id="assessment-topic"
                label="Topic"
                placeholder="e.g., Quadratic Equations, Photosynthesis…"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
              />
            </div>
            <div>
              <label
                htmlFor="assessment-difficulty"
                className="block text-xs font-semibold text-surface-600 dark:text-slate-300 mb-1"
              >
                Difficulty
              </label>
              <select
                id="assessment-difficulty"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>
            <Button
              variant="primary"
              isLoading={creating}
              onClick={() => void handleCreate()}
              className="shimmer-btn !text-[#0a0e14] font-semibold !border-0 rounded-xl"
            >
              Create
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs text-surface-600 dark:text-slate-300">
            <div className="flex items-center gap-2">
              <label htmlFor="q-count" className="font-semibold">
                Questions:
              </label>
              <select
                id="q-count"
                value={questionCount}
                onChange={(e) => setQuestionCount(Number(e.target.value))}
                className="px-2.5 py-1.5 rounded-lg border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-surface-900 dark:text-white"
              >
                {[5, 10, 15, 20, 25].map((n) => (
                  <option key={n} value={n}>
                    {n} Questions
                  </option>
                ))}
              </select>
            </div>
            <div className="flex items-center gap-2">
              <label htmlFor="q-marks" className="font-semibold">
                Marks per question:
              </label>
              <select
                id="q-marks"
                value={marksPerQuestion}
                onChange={(e) => setMarksPerQuestion(Number(e.target.value))}
                className="px-2.5 py-1.5 rounded-lg border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-surface-900 dark:text-white"
              >
                {[1, 2, 3, 4, 5].map((m) => (
                  <option key={m} value={m}>
                    {m} {m === 1 ? "Mark" : "Marks"}
                  </option>
                ))}
              </select>
            </div>
            <span className="text-[#b8921f] dark:text-[#f9d976] font-semibold">
              Total: {questionCount * marksPerQuestion} Marks
            </span>
          </div>
        </section>

        {/* Active Assessment Attempt */}
        {active && active.questions && (
          <section className="rounded-3xl glass-luxury border border-[#d4af37]/40 p-6 space-y-5">
            <div className="flex items-center justify-between border-b border-surface-200 dark:border-white/[0.08] pb-3">
              <div>
                <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                  {active.topic}
                </h3>
                <p className="text-xs text-surface-500 dark:text-slate-400">
                  {active.difficulty} · {active.total_marks} marks
                  {active.time_limit_minutes ? ` · ${active.time_limit_minutes} min` : " · Untimed"}
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setActive(null)}>
                Close
              </Button>
            </div>

            {submitError && (
              <div
                role="alert"
                className="p-3 rounded-xl bg-danger-50 dark:bg-danger-950/50 border border-danger-200 dark:border-danger-700/40 text-xs text-danger-600 dark:text-danger-400"
              >
                {submitError}
              </div>
            )}

            <div className="space-y-4">
              {active.questions.map((q, idx) => (
                <div
                  key={q.id}
                  className="p-4 rounded-2xl border border-surface-200 dark:border-white/[0.08] bg-white/60 dark:bg-white/[0.02] space-y-2"
                >
                  <div className="flex justify-between text-xs text-surface-500 dark:text-slate-400">
                    <span>
                      Q{idx + 1} · {q.concept_label}
                    </span>
                    <span>{q.marks} mark(s)</span>
                  </div>
                  <p className="font-medium text-sm text-surface-900 dark:text-white">
                    {q.question_text}
                  </p>
                  {q.options_json.length > 0 ? (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {q.options_json.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          onClick={() => setAnswers((p) => ({ ...p, [q.id]: opt }))}
                          className={`p-2.5 rounded-xl border text-left text-xs cursor-pointer transition-colors ${
                            answers[q.id] === opt
                              ? "border-[#d4af37] bg-amber-50 dark:bg-[#d4af37]/15 text-surface-900 dark:text-white font-semibold"
                              : "border-surface-200 dark:border-white/10 text-surface-700 dark:text-slate-300 hover:border-[#d4af37]/40"
                          }`}
                        >
                          {opt}
                        </button>
                      ))}
                    </div>
                  ) : (
                    <textarea
                      rows={2}
                      value={answers[q.id] || ""}
                      onChange={(e) => setAnswers((p) => ({ ...p, [q.id]: e.target.value }))}
                      className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white resize-none"
                      placeholder="Write your answer…"
                    />
                  )}
                </div>
              ))}
            </div>

            <Button
              variant="primary"
              size="lg"
              isLoading={submitting}
              onClick={() => void handleSubmit()}
              className="shimmer-btn !text-[#0a0e14] font-semibold !border-0 rounded-full px-8"
            >
              Submit Assessment
            </Button>
          </section>
        )}

        {/* Evaluation Result Review */}
        {result && (
          <section className="rounded-3xl glass-luxury border border-emerald-400/40 p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-serif text-2xl font-semibold text-surface-900 dark:text-white">
                  Assessment Result
                </h3>
                <p className="text-xs text-surface-500 dark:text-slate-400">
                  Correct: {result.correct_count} · Partial: {result.partial_count} · Incorrect: {result.incorrect_count}
                </p>
              </div>
              <div className="text-right">
                <p className="text-3xl font-bold gold-text-gradient">{result.percentage}%</p>
                <p className="text-xs text-surface-500 dark:text-slate-400">
                  {result.total_score}/{result.max_score} marks
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3.5 rounded-2xl bg-emerald-50 dark:bg-emerald-500/10 text-emerald-800 dark:text-emerald-200">
                <strong>Strong Concepts:</strong>{" "}
                {result.strong_concepts_json.join(", ") || "None yet"}
              </div>
              <div className="p-3.5 rounded-2xl bg-amber-50 dark:bg-[#d4af37]/10 text-amber-900 dark:text-[#f9d976]">
                <strong>Needs Revision:</strong>{" "}
                {result.weak_concepts_json.join(", ") || "None"}
              </div>
            </div>

            <div className="space-y-3">
              {result.question_reviews_json.map((r) => (
                <div
                  key={r.question_id}
                  className="p-4 rounded-2xl border border-surface-200 dark:border-white/[0.08] text-xs space-y-1 text-surface-800 dark:text-slate-200"
                >
                  <div className="flex justify-between font-semibold">
                    <span>{r.question_text}</span>
                    <span>
                      {r.marks_awarded}/{r.max_marks}
                    </span>
                  </div>
                  <p>
                    <strong>Your answer:</strong> {r.student_answer || "(blank)"}
                  </p>
                  <p>
                    <strong>Expected:</strong> {r.expected_answer}
                  </p>
                  <p className="text-surface-600 dark:text-slate-400">{r.feedback}</p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Assessments List */}
        {loading ? (
          <LoadingSpinner size="md" label="Loading assessments…" className="py-10" />
        ) : loadError ? (
          <div className="rounded-3xl glass-luxury p-8">
            <ErrorState title="Could not load assessments" message={loadError} onRetry={loadAssessments} />
          </div>
        ) : assessments.length === 0 ? (
          <div className="rounded-3xl glass-luxury p-8">
            <EmptyState
              title="No assessments yet"
              message="Create a practice assessment above or complete a Teaching Room lesson and its checkpoints."
            />
          </div>
        ) : (
          <div className="space-y-3">
            {assessments.map((a) => (
              <div
                key={a.id}
                className="p-5 rounded-3xl glass-luxury glass-luxury-hover flex flex-wrap items-center justify-between gap-3"
              >
                <div>
                  <p className="font-semibold text-sm text-surface-900 dark:text-white">{a.topic}</p>
                  <p className="text-xs text-surface-500 dark:text-slate-400">
                    {a.assessment_type} · {a.difficulty} · {a.total_marks} marks · {a.status.replace(/_/g, " ")}
                  </p>
                  {!a.unlocked && (
                    <p className="text-xs text-amber-700 dark:text-[#f9d976] mt-1">
                      Locked: {a.unlock_reason}
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  {a.status === "evaluated" ? (
                    <Button size="sm" variant="outline" onClick={() => void handleViewResult(a)}>
                      View Results
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!a.unlocked}
                      onClick={() => void handleStart(a)}
                      className="gold-gradient !text-[#0a0e14] !border-0 font-semibold rounded-full px-5"
                    >
                      {a.status === "in_progress" ? "Resume" : "Start"}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
