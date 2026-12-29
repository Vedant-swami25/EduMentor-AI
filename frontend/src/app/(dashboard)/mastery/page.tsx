"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import {
  getStudentProgress,
  listStudentMisconceptions,
  type MisconceptionView,
  type StudentProgressPayload,
} from "@/lib/api/learning";

const STATUS_STYLE: Record<string, string> = {
  mastered: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  demonstrating_understanding: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  practicing: "bg-surface-200 text-surface-700 dark:bg-white/10 dark:text-slate-200",
  in_progress: "bg-surface-200 text-surface-700 dark:bg-white/10 dark:text-slate-200",
  needs_revision: "bg-danger-50 text-danger-600 dark:bg-danger-950/60 dark:text-danger-400",
  not_started: "bg-surface-100 text-surface-500 dark:bg-white/5 dark:text-slate-400",
};

export default function MasteryPage() {
  const [progress, setProgress] = useState<StudentProgressPayload | null>(null);
  const [misconceptions, setMisconceptions] = useState<MisconceptionView[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [prog, misc] = await Promise.all([
        getStudentProgress(),
        listStudentMisconceptions(),
      ]);
      setProgress(prog);
      setMisconceptions(misc);
    } catch {
      setError("We couldn't load your topic mastery right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getStudentProgress(), listStudentMisconceptions()])
      .then(([prog, misc]) => {
        if (!cancelled) {
          setProgress(prog);
          setMisconceptions(misc);
          setError(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError("We couldn't load your topic mastery right now. Please try again.");
        }
      })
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
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-7xl mx-auto space-y-6 stagger-in">
        {loading ? (
          <LoadingSpinner size="md" label="Loading mastery progress…" className="py-16" />
        ) : error ? (
          <div className="rounded-3xl glass-luxury p-8">
            <ErrorState title="Could not load topic mastery" message={error} onRetry={load} />
          </div>
        ) : !progress || progress.mastery.concepts.length === 0 ? (
          <div className="rounded-3xl glass-luxury p-8">
            <EmptyState
              title="No mastery evidence yet"
              message="Complete checkpoints in Teaching Room or take a practice assessment to build clear concept-level mastery."
            />
          </div>
        ) : (
          <>
            {/* Summary Metrics */}
            <section className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {[
                ["Concepts Tracked", progress.mastery.concepts.length],
                ["Mastered", progress.mastery.summary_counts["mastered"] || 0],
                ["Needs Revision", progress.mastery.summary_counts["needs_revision"] || 0],
                ["Learning Signals", progress.mastery.total_events],
              ].map(([label, value]) => (
                <div key={String(label)} className="p-5 rounded-3xl glass-luxury glass-luxury-hover">
                  <p className="text-[11px] uppercase tracking-wider text-surface-500 dark:text-slate-400">
                    {label}
                  </p>
                  <p className="text-2xl font-bold text-surface-900 dark:text-white mt-2">
                    {value}
                  </p>
                </div>
              ))}
            </section>

            {/* Concept Mastery Table */}
            <section className="rounded-3xl glass-luxury overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="border-b border-surface-200 dark:border-white/[0.08] text-xs uppercase tracking-wider text-surface-500 dark:text-slate-400">
                  <tr>
                    <th className="text-left px-5 py-3.5">Concept</th>
                    <th className="text-left px-5 py-3.5">Status</th>
                    <th className="text-left px-5 py-3.5">Evidence</th>
                    <th className="text-left px-5 py-3.5">Details</th>
                    <th className="text-right px-5 py-3.5">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {progress.mastery.concepts.map((c) => (
                    <tr
                      key={c.concept_label}
                      className="border-b border-surface-100 dark:border-white/[0.05] last:border-0"
                    >
                      <td className="px-5 py-3.5 font-semibold text-surface-900 dark:text-white">
                        {c.concept_label}
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`px-2.5 py-1 rounded-full text-[11px] font-semibold whitespace-nowrap ${
                            STATUS_STYLE[c.status] || STATUS_STYLE.not_started
                          }`}
                        >
                          {c.status === "mastered"
                            ? "MASTERY COMPLETE"
                            : "MASTERY INCOMPLETE"}
                        </span>
                        <p className="text-[10px] text-surface-500 dark:text-slate-400 mt-1 capitalize">
                          {c.status.replace(/_/g, " ")}
                        </p>
                      </td>
                      <td className="px-5 py-3.5 text-xs text-surface-500 dark:text-slate-400 whitespace-nowrap">
                        {c.accuracy_pct}% · {c.graded_attempts} tries · {c.distinct_sources} sources
                      </td>
                      <td className="px-5 py-3.5 text-xs text-surface-600 dark:text-slate-300">
                        {c.reason}
                      </td>
                      <td className="px-5 py-3.5 text-right whitespace-nowrap">
                        <Link
                          href={`/teaching-room?topic=${encodeURIComponent(c.concept_label)}`}
                          className="text-xs font-semibold text-[#b8921f] dark:text-[#d4af37] hover:underline"
                        >
                          Practice →
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            {/* Areas to Strengthen */}
            {misconceptions.length > 0 && (
              <section className="rounded-3xl glass-luxury p-6 space-y-3">
                <h2 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                  Areas to Strengthen
                </h2>
                <div className="space-y-2.5">
                  {misconceptions.map((m) => (
                    <div
                      key={m.id}
                      className="p-4 rounded-2xl border border-surface-200 dark:border-white/[0.08] bg-surface-50/80 dark:bg-white/[0.02] text-xs space-y-1"
                    >
                      <div className="flex flex-wrap justify-between gap-2 font-semibold text-surface-900 dark:text-white">
                        <span>
                          {m.concept_label} · {m.error_category.replace(/_/g, " ")}
                        </span>
                        <span className="text-[#b8921f] dark:text-[#d4af37]">
                          {m.resolved ? "Resolved" : "Open"}
                        </span>
                      </div>
                      <p className="text-surface-600 dark:text-slate-300">{m.description}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}

            <p className="text-xs text-surface-500 dark:text-slate-400">
              Mastery updates automatically from your checkpoint answers, revision practice, and assessments.
            </p>
          </>
        )}
      </div>
    </>
  );
}
