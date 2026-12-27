"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import Button from "@/components/ui/Button";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import { useToast } from "@/components/ui/Toast";
import {
  getStudentRoadmap,
  refreshStudentRoadmap,
  type RoadmapItem,
  type StudentRoadmapPayload,
} from "@/lib/api/intelligence";

const CAT_BADGE: Record<string, string> = {
  mastered: "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300",
  recommended: "bg-primary-100 text-primary-700 dark:bg-primary-950 dark:text-primary-300",
  needs_revision: "bg-danger-50 text-danger-600 dark:bg-danger-950 dark:text-danger-400",
  weak: "bg-warning-100 text-warning-700 dark:bg-warning-950 dark:text-warning-300",
  prerequisite: "bg-primary-50 text-primary-700 dark:bg-primary-950/70 dark:text-primary-300",
  current: "bg-surface-200 text-surface-800 dark:bg-surface-800 dark:text-surface-200",
  completed: "bg-accent-50 text-accent-700 dark:bg-accent-950/50 dark:text-accent-300",
  upcoming: "bg-surface-100 text-surface-500 dark:bg-surface-800 dark:text-surface-400",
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
  const [minutes, setMinutes] = useState(30);
  const [priorityMode, setPriorityMode] = useState<string>("");
  const [updating, setUpdating] = useState(false);

  const [subjectFilter, setSubjectFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [selected, setSelected] = useState<RoadmapItem | null>(null);

  useEffect(() => {
    let cancelled = false;
    getStudentRoadmap()
      .then((res) => {
        if (!cancelled) {
          setRoadmap(res);
          setMinutes(res.available_minutes_per_day);
          setPriorityMode(res.priority_mode || "");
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

  async function handleUpdatePlan(overridePriority?: string) {
    setUpdating(true);
    try {
      const updated = await refreshStudentRoadmap({
        available_minutes_per_day: minutes,
        priority_mode: (overridePriority ?? priorityMode) || null,
      });
      setRoadmap(updated);
      if (overridePriority !== undefined) setPriorityMode(overridePriority);
      addToast("success", `Roadmap updated (v${updated.version}).`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to update roadmap.");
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
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto space-y-6">
        {loading ? (
          <LoadingSpinner size="md" label="Building your personalized roadmap…" />
        ) : !roadmap ? (
          <EmptyState
            title="Could not load roadmap"
            message="Please sign in and complete onboarding to generate a prerequisite-aware learning roadmap."
          />
        ) : (
          <>
            {/* Recommended Next Step Banner */}
            {roadmap.recommended_next?.concept_label && (
              <section className="rounded-3xl gradient-hero p-6 text-white flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1 max-w-2xl">
                  <p className="text-xs uppercase tracking-wider text-primary-200 font-semibold">
                    Recommended Next Step · ~{roadmap.recommended_next.estimated_minutes} min
                  </p>
                  <h2 className="text-2xl font-bold">
                    {roadmap.recommended_next.concept_label}
                  </h2>
                  <p className="text-sm text-surface-200">
                    {roadmap.recommended_next.reason}
                  </p>
                </div>
                <Link
                  href="/teaching-room"
                  className="px-6 py-3 rounded-xl bg-white text-primary-700 font-semibold text-sm hover:bg-primary-50 whitespace-nowrap"
                >
                  {roadmap.recommended_next.action === "revise" ? "Revise Now" : "Start Lesson"}
                </Link>
              </section>
            )}

            {/* Intelligent Time Management */}
            <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-bold text-sm">
                    Daily Study Time ({roadmap.time_plan.scenario.replace(/_/g, " ")})
                  </h3>
                  <p className="text-xs text-surface-500 mt-0.5">
                    {roadmap.time_plan.guidance}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <label htmlFor="daily-mins" className="text-xs text-surface-500">
                    Minutes/day:
                  </label>
                  <input
                    id="daily-mins"
                    type="number"
                    min={5}
                    max={480}
                    value={minutes}
                    onChange={(e) => setMinutes(Number(e.target.value))}
                    className="w-20 px-2.5 py-1.5 rounded-lg border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
                  />
                  <Button size="sm" variant="primary" isLoading={updating} onClick={() => handleUpdatePlan()}>
                    Update Plan
                  </Button>
                </div>
              </div>

              {roadmap.time_plan.needs_priority_choice && (
                <div className="flex flex-wrap gap-2 pt-2 border-t border-surface-100 dark:border-surface-800">
                  <span className="text-xs font-semibold text-warning-600 self-center">
                    Choose priority:
                  </span>
                  {PRIORITY_OPTIONS.map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => handleUpdatePlan(opt.value)}
                      className={`px-3 py-1 rounded-lg text-xs font-semibold border cursor-pointer ${
                        priorityMode === opt.value
                          ? "bg-primary-600 text-white border-primary-600"
                          : "border-surface-300 dark:border-surface-700"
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
                  <div
                    key={sp.subject_code}
                    className="p-4 rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 space-y-2"
                  >
                    <div className="flex justify-between text-xs font-semibold">
                      <span>{sp.subject_code}</span>
                      <span>{sp.progress_pct}%</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-surface-200 dark:bg-surface-800 overflow-hidden">
                      <div
                        className="h-full bg-primary-600"
                        style={{ width: `${sp.progress_pct}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-surface-500">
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
                className="px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-xs"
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
                className="px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-xs"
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
                    className={`w-full text-left p-4 rounded-2xl border-2 transition-all bg-white dark:bg-surface-900 cursor-pointer ${
                      selected?.concept_label === item.concept_label
                        ? "border-primary-500"
                        : "border-surface-200 dark:border-surface-800 hover:border-primary-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="font-semibold text-sm truncate">
                          {item.concept_label}
                        </p>
                        <p className="text-[11px] text-surface-500 mt-0.5">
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
                      <p className="text-[11px] text-warning-600 dark:text-warning-400 mt-1.5">
                        Requires prerequisite(s): {item.locked_by_prerequisites.join(", ")}
                      </p>
                    )}
                  </button>
                ))}
              </div>

              {/* Concept Detail Side Card */}
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 h-fit sticky top-20 space-y-3">
                {!selected ? (
                  <p className="text-sm text-surface-500">
                    Select any concept node to inspect prerequisites, mastery status, and recommendation rationale.
                  </p>
                ) : (
                  <>
                    <h3 className="font-bold text-base">{selected.concept_label}</h3>
                    <p className="text-xs text-surface-500">
                      Status: <strong>{selected.learning_status.replace(/_/g, " ")}</strong> · Priority {selected.priority_score}
                    </p>
                    <p className="text-sm text-surface-700 dark:text-surface-300">
                      {selected.reason}
                    </p>
                    {selected.locked_by_prerequisites.length > 0 && (
                      <div className="text-xs p-2.5 rounded-lg bg-warning-50 dark:bg-warning-950/40 text-warning-700 dark:text-warning-300">
                        Recommended prerequisites first: {selected.locked_by_prerequisites.join(", ")}
                      </div>
                    )}
                    <Link
                      href="/teaching-room"
                      className="inline-block px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700"
                    >
                      {selected.learning_status === "needs_revision" ? "Revise in Teaching Room" : "Open in Teaching Room"}
                    </Link>
                  </>
                )}
              </div>
            </section>

            <p className="text-xs text-surface-400">{roadmap.note}</p>
          </>
        )}
      </div>
    </>
  );
}
