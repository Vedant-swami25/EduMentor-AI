"use client";

import { useEffect, useState } from "react";
import Header from "@/components/dashboard/Header";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import {
  getStudentProgress,
  listStudentMisconceptions,
  type MisconceptionView,
  type StudentProgressPayload,
} from "@/lib/api/learning";

const STATUS_STYLE: Record<string, string> = {
  mastered: "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300",
  demonstrating_understanding: "bg-primary-100 text-primary-700 dark:bg-primary-950 dark:text-primary-300",
  practicing: "bg-surface-200 text-surface-700 dark:bg-surface-800 dark:text-surface-300",
  in_progress: "bg-surface-200 text-surface-700 dark:bg-surface-800 dark:text-surface-300",
  needs_revision: "bg-danger-50 text-danger-600 dark:bg-danger-950 dark:text-danger-400",
  not_started: "bg-surface-100 text-surface-500 dark:bg-surface-800 dark:text-surface-400",
};

export default function MasteryPage() {
  const [progress, setProgress] = useState<StudentProgressPayload | null>(null);
  const [misconceptions, setMisconceptions] = useState<MisconceptionView[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getStudentProgress(), listStudentMisconceptions()])
      .then(([prog, misc]) => {
        if (!cancelled) {
          setProgress(prog);
          setMisconceptions(misc);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <Header title="Topic Mastery" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto space-y-6">
        {loading ? (
          <LoadingSpinner size="md" label="Loading mastery progress…" />
        ) : !progress || progress.mastery.concepts.length === 0 ? (
          <EmptyState
            title="No mastery evidence yet"
            message="Complete checkpoints in Teaching Room or take a practice assessment to build transparent concept-level mastery."
          />
        ) : (
          <>
            {/* Summary Metrics */}
            <section className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {[
                ["Concepts Tracked", progress.mastery.concepts.length],
                ["Mastered", progress.mastery.summary_counts["mastered"] || 0],
                ["Needs Revision", progress.mastery.summary_counts["needs_revision"] || 0],
                ["Evidence Events", progress.mastery.total_events],
              ].map(([label, value]) => (
                <div
                  key={String(label)}
                  className="p-4 rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900"
                >
                  <p className="text-xs text-surface-500">{label}</p>
                  <p className="text-2xl font-bold mt-1">{value}</p>
                </div>
              ))}
            </section>

            {/* Concept Mastery Table */}
            <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="border-b border-surface-200 dark:border-surface-800 text-xs uppercase text-surface-500">
                  <tr>
                    <th className="text-left px-4 py-3">Concept</th>
                    <th className="text-left px-4 py-3">Status</th>
                    <th className="text-left px-4 py-3">Evidence</th>
                    <th className="text-left px-4 py-3">Why</th>
                  </tr>
                </thead>
                <tbody>
                  {progress.mastery.concepts.map((c) => (
                    <tr
                      key={c.concept_label}
                      className="border-b border-surface-100 dark:border-surface-800/60"
                    >
                      <td className="px-4 py-3 font-semibold">{c.concept_label}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`px-2.5 py-1 rounded-full text-[11px] font-semibold whitespace-nowrap ${
                            STATUS_STYLE[c.status] || STATUS_STYLE.not_started
                          }`}
                        >
                          {c.status.replace(/_/g, " ")}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-surface-500 whitespace-nowrap">
                        {c.accuracy_pct}% · {c.graded_attempts} tries · {c.distinct_sources} sources
                      </td>
                      <td className="px-4 py-3 text-xs text-surface-600 dark:text-surface-400">
                        {c.reason}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            {/* Misconceptions */}
            {misconceptions.length > 0 && (
              <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-3">
                <h2 className="font-bold text-base">Areas to Strengthen</h2>
                <div className="space-y-2">
                  {misconceptions.map((m) => (
                    <div
                      key={m.id}
                      className="p-3 rounded-xl bg-surface-50 dark:bg-surface-950 text-xs space-y-1"
                    >
                      <div className="flex justify-between font-semibold">
                        <span>{m.concept_label} · {m.error_category.replace(/_/g, " ")}</span>
                        <span>
                          {m.confidence_level} confidence · {m.resolved ? "Resolved" : "Open"}
                        </span>
                      </div>
                      <p className="text-surface-600 dark:text-surface-400">{m.description}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}

            <p className="text-xs text-surface-400">
              Mastery updates automatically from your checkpoint answers, revision practice, and assessments.
            </p>
          </>
        )}
      </div>
    </>
  );
}
