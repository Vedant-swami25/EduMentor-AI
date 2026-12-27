"use client";

import { useEffect, useState } from "react";
import Header from "@/components/dashboard/Header";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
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

export default function AssessmentPage() {
  const { addToast } = useToast();
  const [assessments, setAssessments] = useState<AssessmentRecord[]>([]);
  const [loading, setLoading] = useState(true);

  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [questionCount, setQuestionCount] = useState(5);
  const [creating, setCreating] = useState(false);

  const [active, setActive] = useState<AssessmentRecord | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<AssessmentResultRecord | null>(null);

  useEffect(() => {
    let cancelled = false;
    listAssessments()
      .then((rows) => {
        if (!cancelled) setAssessments(rows);
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function refresh() {
    setLoading(true);
    try {
      setAssessments(await listAssessments());
    } finally {
      setLoading(false);
    }
  }

  async function handleCreate() {
    if (!topic.trim()) return;
    setCreating(true);
    try {
      const created = await createAssessment({
        topic: topic.trim(),
        assessment_type: "practice",
        difficulty,
        question_count: questionCount,
      });
      setTopic("");
      await refresh();
      addToast("success", `Assessment created (${created.total_marks} marks).`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to create assessment.");
    } finally {
      setCreating(false);
    }
  }

  async function handleStart(a: AssessmentRecord) {
    setResult(null);
    try {
      const started = await startAssessment(a.id);
      setActive(started);
      setAnswers({});
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Assessment is locked.");
    }
  }

  async function handleViewResult(a: AssessmentRecord) {
    try {
      const rows = await getAssessmentResults(a.id);
      if (rows.length > 0) {
        setActive(null);
        setResult(rows[0]);
      } else {
        addToast("info", "No evaluated result found yet.");
      }
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to load results.");
    }
  }

  async function handleSubmit() {
    if (!active) return;
    setSubmitting(true);
    try {
      const idempKey = `sub-${active.id}-${Object.keys(answers).length}`;
      const res = await submitAssessment(active.id, {
        answers,
        idempotency_key: idempKey,
      });
      setResult(res);
      setActive(null);
      await refresh();
      addToast("success", `Evaluated: ${res.percentage}%`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <Header title="Assessment" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-5xl mx-auto space-y-6">
        {/* Create Practice Assessment */}
        <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-4">
          <h2 className="text-lg font-bold">Create Practice Assessment</h2>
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
              <label htmlFor="assessment-difficulty" className="block text-xs font-semibold mb-1">
                Difficulty
              </label>
              <select
                id="assessment-difficulty"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>
            <Button variant="primary" isLoading={creating} onClick={handleCreate}>
              Create
            </Button>
          </div>
          <div className="flex items-center gap-3 text-xs text-surface-500">
            <label htmlFor="q-count">Questions:</label>
            <input
              id="q-count"
              type="number"
              min={1}
              max={15}
              value={questionCount}
              onChange={(e) => setQuestionCount(Number(e.target.value))}
              className="w-16 px-2 py-1 rounded-lg border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950"
            />
          </div>
        </section>

        {/* Active Assessment Attempt */}
        {active && active.questions && (
          <section className="rounded-3xl border border-primary-300 dark:border-primary-800 bg-white dark:bg-surface-900 p-6 space-y-5">
            <div className="flex items-center justify-between border-b border-surface-200 dark:border-surface-800 pb-3">
              <div>
                <h3 className="text-lg font-bold">{active.topic}</h3>
                <p className="text-xs text-surface-500">
                  {active.difficulty} · {active.total_marks} marks
                  {active.time_limit_minutes ? ` · ${active.time_limit_minutes} min` : " · Untimed"}
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setActive(null)}>
                Close
              </Button>
            </div>

            <div className="space-y-4">
              {active.questions.map((q, idx) => (
                <div key={q.id} className="p-4 rounded-xl border border-surface-200 dark:border-surface-800 space-y-2">
                  <div className="flex justify-between text-xs text-surface-500">
                    <span>Q{idx + 1} · {q.concept_label}</span>
                    <span>{q.marks} mark(s)</span>
                  </div>
                  <p className="font-medium text-sm">{q.question_text}</p>
                  {q.options_json.length > 0 ? (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {q.options_json.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          onClick={() => setAnswers((p) => ({ ...p, [q.id]: opt }))}
                          className={`p-2.5 rounded-lg border text-left text-xs cursor-pointer ${
                            answers[q.id] === opt
                              ? "border-primary-500 bg-primary-50 dark:bg-primary-950/60"
                              : "border-surface-200 dark:border-surface-700"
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
                      className="w-full px-3 py-2 rounded-lg border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm resize-none"
                      placeholder="Write your answer…"
                    />
                  )}
                </div>
              ))}
            </div>

            <Button variant="primary" size="lg" isLoading={submitting} onClick={handleSubmit}>
              Submit Assessment
            </Button>
          </section>
        )}

        {/* Evaluation Result Review */}
        {result && (
          <section className="rounded-3xl border border-accent-300 dark:border-accent-800 bg-white dark:bg-surface-900 p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-xl font-bold">Assessment Result</h3>
                <p className="text-xs text-surface-500">
                  Correct: {result.correct_count} · Partial: {result.partial_count} · Incorrect: {result.incorrect_count}
                </p>
              </div>
              <div className="text-right">
                <p className="text-3xl font-bold text-primary-600 dark:text-primary-400">
                  {result.percentage}%
                </p>
                <p className="text-xs text-surface-500">
                  {result.total_score}/{result.max_score} marks
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-accent-50 dark:bg-accent-950/30">
                <strong>Strong Concepts:</strong>{" "}
                {result.strong_concepts_json.join(", ") || "None yet"}
              </div>
              <div className="p-3 rounded-xl bg-warning-50 dark:bg-warning-950/30">
                <strong>Needs Revision:</strong>{" "}
                {result.weak_concepts_json.join(", ") || "None"}
              </div>
            </div>

            <div className="space-y-3">
              {result.question_reviews_json.map((r) => (
                <div key={r.question_id} className="p-4 rounded-xl border border-surface-200 dark:border-surface-800 text-xs space-y-1">
                  <div className="flex justify-between font-semibold">
                    <span>{r.question_text}</span>
                    <span>{r.marks_awarded}/{r.max_marks}</span>
                  </div>
                  <p><strong>Your answer:</strong> {r.student_answer || "(blank)"}</p>
                  <p><strong>Expected:</strong> {r.expected_answer}</p>
                  <p className="text-surface-600 dark:text-surface-400">{r.feedback}</p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Assessments List */}
        {loading ? (
          <LoadingSpinner size="md" label="Loading assessments…" />
        ) : assessments.length === 0 ? (
          <EmptyState
            title="No assessments yet"
            message="Create a practice assessment above or complete a Teaching Room lesson and its checkpoints."
          />
        ) : (
          <div className="space-y-3">
            {assessments.map((a) => (
              <div
                key={a.id}
                className="p-4 rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 flex flex-wrap items-center justify-between gap-3"
              >
                <div>
                  <p className="font-semibold text-sm">{a.topic}</p>
                  <p className="text-xs text-surface-500">
                    {a.assessment_type} · {a.difficulty} · {a.total_marks} marks · Status: {a.status}
                  </p>
                  {!a.unlocked && (
                    <p className="text-xs text-warning-600 dark:text-warning-400 mt-1">
                      Locked: {a.unlock_reason}
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  {a.status === "evaluated" ? (
                    <Button size="sm" variant="outline" onClick={() => handleViewResult(a)}>
                      View Results
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!a.unlocked}
                      onClick={() => handleStart(a)}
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
