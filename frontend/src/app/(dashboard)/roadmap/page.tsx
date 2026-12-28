"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import GoldProgressBar from "@/components/ui/GoldProgressBar";
import Button from "@/components/ui/Button";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { useToast } from "@/components/ui/Toast";
import {
  getStudentRoadmap,
  refreshStudentRoadmap,
  type RoadmapItem,
  type StudentRoadmapPayload,
} from "@/lib/api/intelligence";

const CAT_BADGE: Record<string, string> = {
  mastered: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  recommended: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  needs_revision: "bg-danger-50 text-danger-600 dark:bg-danger-950/60 dark:text-danger-400",
  weak: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
  prerequisite: "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300",
  current: "bg-surface-200 text-surface-800 dark:bg-white/10 dark:text-white",
  completed: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300",
  upcoming: "bg-surface-100 text-surface-500 dark:bg-white/5 dark:text-slate-400",
};

const PRIORITY_OPTIONS = [
  { value: "exam_prep", label: "Exam Prep" },
  { value: "revision", label: "Revision First" },
  { value: "high_priority", label: "High-Priority Only" },
  { value: "multi_session", label: "Split Across Sessions" },
];

export default function RoadmapPage() {
  const { addToast } = useToast();
  const [roadmap, setRoadmap] = useState<StudentRoadmapPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [minutes, setMinutes] = useState(30);
  const [priorityMode, setPriorityMode] = useState<string>("");
  const [updating, setUpdating] = useState(false);

  const [subjectFilter, setSubjectFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [selected, setSelected] = useState<RoadmapItem | null>(null);

  const loadRoadmap = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getStudentRoadmap();
      setRoadmap(res);
      setMinutes(res.available_minutes_per_day);
      setPriorityMode(res.priority_mode || "");
    } catch {
      setError("We couldn't load your learning roadmap right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    getStudentRoadmap()
      .then((res) => {
        if (!cancelled) {
          setRoadmap(res);
          setMinutes(res.available_minutes_per_day);
          setPriorityMode(res.priority_mode || "");
          setError(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError("We couldn't load your learning roadmap right now. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleUpdatePlan(overridePriority?: string) {
    setUpdating(true);
    try {
      const updated = await refreshStudentRoadmap({
        available_minutes_per_day: Math.max(5, Math.min(480, minutes)),
        priority_mode: (overridePriority ?? priorityMode) || null,
      });
      setRoadmap(updated);
      if (overridePriority !== undefined) setPriorityMode(overridePriority);
      addToast("success", "Your study roadmap has been updated.");
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Could not update your roadmap.");
    } finally {
      setUpdating(false);
    }
  }

  const subjects = Array.from(
    new Set((roadmap?.items || []).map((i) => i.subject_code || "CUSTOM"))
  );
  const filteredItems = (roadmap?.items || []).filter((item) => {
    const okSub = subjectFilter === "all" || (item.subject_code || "CUSTOM") === subjectFilter;
    const okSt = statusFilter === "all" || item.category === statusFilter;
    return okSub && okSt;
  });

  return (
    <>
      <Header title="Learning Roadmap" />
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-7xl mx-auto space-y-6 stagger-in">
        {loading ? (
          <LoadingSpinner size="md" label="Preparing your personalized roadmap…" className="py-16" />
        ) : error ? (
          <div className="rounded-3xl glass-luxury p-8">
            <ErrorState title="Could not load roadmap" message={error} onRetry={loadRoadmap} />
          </div>
        ) : !roadmap ? (
          <div className="rounded-3xl glass-luxury p-8">
            <EmptyState
              title="No roadmap available yet"
              message="Complete onboarding to generate your personalized study plan."
            />
          </div>
        ) : (
          <>
            {/* Recommended Next Step Banner */}
            {roadmap.recommended_next?.concept_label && (
              <section className="rounded-[2.5rem] glass-luxury gold-mesh-hero p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-5">
                <div className="space-y-1.5 max-w-2xl">
                  <p className="text-xs uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37] font-semibold">
                    Recommended Next Step · ~{roadmap.recommended_next.estimated_minutes} min
                  </p>
                  <h2 className="font-serif text-2xl md:text-3xl font-semibold text-surface-900 dark:text-white">
                    {roadmap.recommended_next.concept_label}
                  </h2>
                  <p className="text-sm text-surface-600 dark:text-slate-300">
                    {roadmap.recommended_next.reason}
                  </p>
                </div>
                <Link
                  href={`/teaching-room?topic=${encodeURIComponent(roadmap.recommended_next.concept_label)}`}
                  className="shimmer-btn px-7 py-3 rounded-full text-[#0a0e14] font-semibold text-sm whitespace-nowrap text-center"
                >
                  {roadmap.recommended_next.action === "revise" ? "Revise Now" : "Start Lesson"}
                </Link>
              </section>
            )}

            {/* Daily Study Planner */}
            <section className="rounded-3xl glass-luxury p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-semibold text-sm text-surface-900 dark:text-white">
                    Daily Study Time ({roadmap.time_plan.scenario.replace(/_/g, " ")})
                  </h3>
                  <p className="text-xs text-surface-500 dark:text-slate-400 mt-0.5">
                    {roadmap.time_plan.guidance}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <label htmlFor="daily-mins" className="text-xs text-surface-500 dark:text-slate-400">
                    Minutes/day:
                  </label>
                  <input
                    id="daily-mins"
                    type="number"
                    min={5}
                    max={480}
                    value={minutes}
                    onChange={(e) => setMinutes(Number(e.target.value))}
                    className="w-20 px-2.5 py-1.5 rounded-xl border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
                  />
                  <Button
                    size="sm"
                    variant="primary"
                    isLoading={updating}
                    onClick={() => void handleUpdatePlan()}
                    className="gold-gradient !text-[#0a0e14] !border-0 font-semibold rounded-full px-4"
                  >
                    Update Plan
                  </Button>
                </div>
              </div>

              {roadmap.time_plan.needs_priority_choice && (
                <div className="flex flex-wrap gap-2 pt-2 border-t border-surface-200 dark:border-white/[0.08]">
                  <span className="text-xs font-semibold text-[#b8921f] dark:text-[#d4af37] self-center">
                    Choose priority:
                  </span>
                  {PRIORITY_OPTIONS.map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => void handleUpdatePlan(opt.value)}
                      className={`px-3 py-1 rounded-full text-xs font-semibold border cursor-pointer ${
                        priorityMode === opt.value
                          ? "gold-gradient text-[#0a0e14] border-transparent"
                          : "border-surface-300 dark:border-white/10 text-surface-700 dark:text-slate-300"
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              )}
            </section>

            {/* Subject-Wise Progress */}
            {roadmap.subject_progress.length > 0 && (
              <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {roadmap.subject_progress.map((sp) => (
                  <div key={sp.subject_code} className="p-4 rounded-3xl glass-luxury space-y-2">
                    <div className="flex justify-between text-xs font-semibold">
                      <span className="text-surface-900 dark:text-white">{sp.subject_code}</span>
                      <span className="text-[#b8921f] dark:text-[#d4af37]">{sp.progress_pct}%</span>
                    </div>
                    <GoldProgressBar value={sp.progress_pct} />
                    <p className="text-[11px] text-surface-500 dark:text-slate-400">
                      {sp.mastered}/{sp.total} mastered · {sp.needs_revision} revision
                    </p>
                  </div>
                ))}
              </section>
            )}

            {/* Filters */}
            <section className="flex flex-wrap gap-3 items-center">
              <select
                aria-label="Filter by subject"
                value={subjectFilter}
                onChange={(e) => setSubjectFilter(e.target.value)}
                className="px-3.5 py-2 rounded-full border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-xs text-surface-900 dark:text-white"
              >
                <option value="all">All Subjects</option>
                {subjects.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3.5 py-2 rounded-full border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-xs text-surface-900 dark:text-white"
              >
                <option value="all">All Categories</option>
                <option value="recommended">Recommended</option>
                <option value="needs_revision">Needs Revision</option>
                <option value="weak">Weak</option>
                <option value="prerequisite">Prerequisite</option>
                <option value="current">Current</option>
                <option value="upcoming">Upcoming</option>
                <option value="mastered">Mastered</option>
              </select>
            </section>

            {/* Roadmap Sequence Nodes */}
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-5">
              <div className="lg:col-span-2 space-y-2.5">
                {filteredItems.map((item, idx) => (
                  <button
                    key={`${item.concept_label}-${idx}`}
                    type="button"
                    onClick={() => setSelected(item)}
                    className={`w-full text-left p-4 rounded-3xl border transition-all glass-luxury cursor-pointer ${
                      selected?.concept_label === item.concept_label
                        ? "border-[#d4af37]"
                        : "border-surface-200 dark:border-white/[0.08] hover:border-[#d4af37]/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="font-semibold text-sm text-surface-900 dark:text-white truncate">
                          {item.concept_label}
                        </p>
                        <p className="text-[11px] text-surface-500 dark:text-slate-400 mt-0.5">
                          {item.subject_code || "Custom"} · {item.chapter_name || "General"} · ~{item.estimated_minutes} min
                          {item.postponed ? " · postponed (time limit)" : ""}
                        </p>
                      </div>
                      <span
                        className={`px-2.5 py-1 rounded-full text-[11px] font-semibold whitespace-nowrap ${
                          CAT_BADGE[item.category] || CAT_BADGE.upcoming
                        }`}
                      >
                        {item.category.replace(/_/g, " ")}
                      </span>
                    </div>
                    {item.locked_by_prerequisites.length > 0 && (
                      <p className="text-[11px] text-amber-700 dark:text-[#f9d976] mt-1.5">
                        Requires prerequisite(s): {item.locked_by_prerequisites.join(", ")}
                      </p>
                    )}
                  </button>
                ))}
              </div>

              {/* Concept Detail Side Card */}
              <div className="rounded-3xl glass-luxury p-6 h-fit sticky top-24 space-y-3">
                {!selected ? (
                  <p className="text-sm text-surface-500 dark:text-slate-400">
                    Select any topic to see its prerequisites, current status, and why it is recommended next.
                  </p>
                ) : (
                  <>
                    <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                      {selected.concept_label}
                    </h3>
                    <p className="text-xs text-surface-500 dark:text-slate-400">
                      Status: <strong>{selected.learning_status.replace(/_/g, " ")}</strong> · ~{selected.estimated_minutes} min
                    </p>
                    <p className="text-sm text-surface-700 dark:text-slate-300">
                      {selected.reason}
                    </p>
                    {selected.locked_by_prerequisites.length > 0 && (
                      <div className="text-xs p-3 rounded-2xl bg-amber-50 dark:bg-[#d4af37]/10 text-amber-900 dark:text-[#f9d976]">
                        Suggested first: {selected.locked_by_prerequisites.join(", ")}
                      </div>
                    )}
                    <Link
                      href={`/teaching-room?topic=${encodeURIComponent(selected.concept_label)}`}
                      className="inline-block px-5 py-2.5 rounded-full gold-gradient text-[#0a0e14] text-xs font-semibold hover:opacity-95"
                    >
                      {selected.learning_status === "needs_revision"
                        ? "Revise in Studio"
                        : "Open in Studio"}
                    </Link>
                  </>
                )}
              </div>
            </section>

            <p className="text-xs text-surface-500 dark:text-slate-400">{roadmap.note}</p>
          </>
        )}
      </div>
    </>
  );
}
