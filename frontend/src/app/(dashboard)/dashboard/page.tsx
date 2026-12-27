"use client";

/* ============================================
   EduMentorAI — Functional Student Dashboard (Phase 1)
   ============================================ */

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth/context";
import Header from "@/components/dashboard/Header";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import ErrorState from "@/components/ui/ErrorState";
import { getStudentDashboard } from "@/lib/api/learner";
import {
  getStudentRoadmap,
  type RecommendedNext,
  type StudentRoadmapPayload,
} from "@/lib/api/intelligence";
import type { StudentDashboard } from "@/lib/types";

function formatClassLabel(level?: string | null): string {
  if (!level) return "Not set";
  if (level === "others") return "Others";
  return level.replace("class_", "Class ");
}

function formatBoardLabel(board?: string | null): string {
  if (!board) return "—";
  if (board === "STATE_BOARD") return "State Board";
  return board;
}

function formatEventTitle(eventType: string): string {
  switch (eventType) {
    case "account_created":
      return "Account created";
    case "user_logged_in":
      return "Signed in";
    case "onboarding_completed":
      return "Completed onboarding";
    case "profile_updated":
      return "Updated learning profile";
    case "password_reset_requested":
      return "Password reset requested";
    case "password_reset_completed":
      return "Password updated";
    default:
      return eventType.replace(/_/g, " ");
  }
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState<StudentDashboard | null>(null);
  const [roadmap, setRoadmap] = useState<StudentRoadmapPayload | null>(null);
  const [nextRec, setNextRec] = useState<RecommendedNext | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getStudentDashboard();
      setDashboard(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    getStudentDashboard()
      .then((data) => {
        if (!cancelled) setDashboard(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load dashboard data");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    getStudentRoadmap()
      .then((res) => {
        if (!cancelled) {
          setRoadmap(res);
          if (res.recommended_next?.concept_label) {
            setNextRec(res.recommended_next);
          }
        }
      })
      .catch(() => {
        // Non-blocking intelligence recommendation
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const firstName = (dashboard?.user_name || user?.name || "Student").split(" ")[0];
  const profile = dashboard?.profile;
  const strongSet = new Set(profile?.strong_subjects || []);
  const weakSet = new Set(profile?.weak_subjects || []);

  return (
    <>
      <Header title="Dashboard" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto space-y-8 animate-fade-in">
        {/* Welcome banner */}
        <section className="rounded-3xl gradient-hero p-6 md:p-8 text-white shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div>
            <p className="text-xs uppercase tracking-wider text-primary-200 font-semibold mb-2">
              Student Dashboard
            </p>
            <h2 className="text-2xl md:text-3xl font-bold mb-2">
              Welcome back, {firstName}
            </h2>
            <p className="text-sm md:text-base text-surface-200 max-w-xl">
              {profile?.onboarding_completed
                ? profile.education_level === "others"
                  ? "Your account is ready for custom topic-based learning."
                  : `Studying ${formatClassLabel(profile.education_level)} · ${formatBoardLabel(profile.board)}${profile.board_region ? ` (${profile.board_region})` : ""}`
                : "Finish onboarding to personalize your curriculum and subjects."}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/teaching-room"
              className="px-6 py-3 rounded-xl bg-white text-primary-700 font-semibold text-sm hover:bg-primary-50 transition-colors shadow-sm"
            >
              Start Learning
            </Link>
            {!profile?.onboarding_completed && (
              <Link
                href="/onboarding"
                className="px-6 py-3 rounded-xl border border-white/30 text-white font-semibold text-sm hover:bg-white/10 transition-colors"
              >
                Complete Onboarding
              </Link>
            )}
          </div>
        </section>

        {loading ? (
          <div className="py-12">
            <LoadingSpinner size="lg" label="Loading your learning overview…" />
          </div>
        ) : error ? (
          <ErrorState
            title="Could not load dashboard"
            message={error}
            onRetry={loadDashboard}
          />
        ) : (
          <>
            {/* Learning Overview Metrics */}
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5">
                <p className="text-xs font-medium text-surface-500 dark:text-surface-400 mb-1">
                  Class / Level
                </p>
                <p className="text-xl font-bold text-surface-900 dark:text-white">
                  {formatClassLabel(profile?.education_level)}
                </p>
              </div>
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5">
                <p className="text-xs font-medium text-surface-500 dark:text-surface-400 mb-1">
                  Board
                </p>
                <p className="text-xl font-bold text-surface-900 dark:text-white">
                  {profile?.education_level === "others"
                    ? "Independent"
                    : formatBoardLabel(profile?.board)}
                </p>
              </div>
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5">
                <p className="text-xs font-medium text-surface-500 dark:text-surface-400 mb-1">
                  Enrolled Subjects
                </p>
                <p className="text-xl font-bold text-primary-600 dark:text-primary-400">
                  {dashboard?.total_subjects ?? 0}
                </p>
              </div>
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5">
                <p className="text-xs font-medium text-surface-500 dark:text-surface-400 mb-1">
                  Strong / Weak
                </p>
                <p className="text-xl font-bold text-surface-900 dark:text-white">
                  <span className="text-accent-600 dark:text-accent-400">
                    {dashboard?.strong_count ?? 0}
                  </span>
                  {" / "}
                  <span className="text-warning-600 dark:text-warning-400">
                    {dashboard?.weak_count ?? 0}
                  </span>
                </p>
              </div>
            </section>

            {/* Student Profile + Subject Overview */}
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-surface-900 dark:text-white">
                    Subject Overview
                  </h3>
                  <Link
                    href="/learn"
                    className="text-sm font-medium text-primary-600 dark:text-primary-400 hover:underline"
                  >
                    Open Learn →
                  </Link>
                </div>

                {!profile?.onboarding_completed ? (
                  <p className="text-sm text-surface-500 dark:text-surface-400 py-6">
                    Complete onboarding to view your enrolled subjects and strong/weak indicators.
                  </p>
                ) : profile.education_level === "others" ? (
                  <div className="rounded-xl bg-surface-50 dark:bg-surface-950 border border-surface-200 dark:border-surface-800 p-5">
                    <p className="text-sm font-medium text-surface-800 dark:text-surface-200 mb-1">
                      Independent / Custom Level
                    </p>
                    <p className="text-sm text-surface-500 dark:text-surface-400">
                      No board or fixed subject list is assigned. You can browse any curriculum in{" "}
                      <Link href="/learn" className="text-primary-600 dark:text-primary-400 hover:underline">
                        Learn
                      </Link>
                      . Use the Teaching Room anytime to explore custom topics at your own pace.
                    </p>
                  </div>
                ) : profile.subject_details.length === 0 ? (
                  <p className="text-sm text-surface-500 dark:text-surface-400 py-6">
                    No subjects enrolled yet.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {profile.subject_details.map((subj) => {
                      const isStrong = strongSet.has(subj.code);
                      const isWeak = weakSet.has(subj.code);
                      return (
                        <div
                          key={subj.code}
                          className="p-4 rounded-xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950 flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <p className="font-semibold text-sm text-surface-900 dark:text-white truncate">
                              {subj.name}
                            </p>
                            {subj.category && (
                              <p className="text-xs text-surface-500 dark:text-surface-400">
                                {subj.category}
                              </p>
                            )}
                          </div>
                          <div className="flex-shrink-0">
                            {isStrong && (
                              <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300">
                                Strong
                              </span>
                            )}
                            {isWeak && (
                              <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-warning-100 text-warning-700 dark:bg-warning-950 dark:text-warning-300">
                                Focus
                              </span>
                            )}
                            {!isStrong && !isWeak && (
                              <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-surface-200 text-surface-600 dark:bg-surface-800 dark:text-surface-400">
                                Standard
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Student Profile Summary */}
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-surface-900 dark:text-white">
                    Your Profile
                  </h3>
                  <Link
                    href="/profile"
                    className="text-xs font-medium text-primary-600 dark:text-primary-400 hover:underline"
                  >
                    View
                  </Link>
                </div>
                <dl className="space-y-3 text-sm">
                  <div>
                    <dt className="text-surface-500 dark:text-surface-400">Name</dt>
                    <dd className="font-medium text-surface-900 dark:text-white">
                      {dashboard?.user_name || user?.name}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-surface-500 dark:text-surface-400">Email</dt>
                    <dd className="font-medium text-surface-900 dark:text-white truncate">
                      {dashboard?.user_email || user?.email}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-surface-500 dark:text-surface-400">Education</dt>
                    <dd className="font-medium text-surface-900 dark:text-white">
                      {formatClassLabel(profile?.education_level)}
                    </dd>
                  </div>
                  {profile?.board && (
                    <div>
                      <dt className="text-surface-500 dark:text-surface-400">Board</dt>
                      <dd className="font-medium text-surface-900 dark:text-white">
                        {formatBoardLabel(profile.board)}
                        {profile.board_region ? ` (${profile.board_region})` : ""}
                      </dd>
                    </div>
                  )}
                </dl>
              </div>
            </section>

            {/* Recent Activity + Recommended Learning Placeholder */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6">
                <h3 className="text-lg font-semibold text-surface-900 dark:text-white mb-4">
                  Recent Activity
                </h3>
                {!dashboard?.recent_activity?.length ? (
                  <p className="text-sm text-surface-500 dark:text-surface-400">
                    No activity recorded yet.
                  </p>
                ) : (
                  <ul className="space-y-3">
                    {dashboard.recent_activity.map((ev) => (
                      <li
                        key={ev.id}
                        className="flex items-center justify-between gap-3 py-2 border-b border-surface-100 dark:border-surface-800 last:border-0"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="w-2 h-2 rounded-full bg-primary-500 flex-shrink-0" />
                          <span className="text-sm text-surface-800 dark:text-surface-200 truncate">
                            {formatEventTitle(ev.event_type)}
                          </span>
                        </div>
                        <span className="text-xs text-surface-400 whitespace-nowrap">
                          {new Date(ev.created_at).toLocaleDateString()}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rounded-2xl border border-primary-200 dark:border-primary-800/70 bg-primary-50/50 dark:bg-primary-950/30 p-6 flex flex-col justify-between">
                <div>
                  <span className="inline-block px-2.5 py-1 rounded-full text-xs font-semibold bg-primary-100 dark:bg-primary-900/60 text-primary-700 dark:text-primary-300 mb-3">
                    {nextRec?.concept_label ? "Learning Intelligence" : "Recommended Learning"}
                  </span>
                  <h3 className="text-lg font-semibold text-surface-900 dark:text-white mb-2">
                    {nextRec?.concept_label || "Start Your Next Concept"}
                  </h3>
                  <p className="text-sm text-surface-600 dark:text-surface-400">
                    {nextRec?.reason ||
                      dashboard?.recommendations_message ||
                      "Open your Learning Roadmap or Teaching Room to start building mastery evidence."}
                  </p>
                  {roadmap && (
                    <div className="mt-3 pt-3 border-t border-primary-200/70 dark:border-primary-800/60 flex flex-wrap gap-3 text-xs text-surface-600 dark:text-surface-400">
                      <span>
                        <strong>{roadmap.summary_counts["mastered"] || 0}</strong> mastered
                      </span>
                      <span>
                        <strong>{roadmap.summary_counts["needs_revision"] || 0}</strong> need revision
                      </span>
                      <span>
                        <strong>
                          {roadmap.items.filter((i) => i.category === "upcoming").length}
                        </strong>{" "}
                        upcoming
                      </span>
                    </div>
                  )}
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  <Link
                    href="/teaching-room"
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors"
                  >
                    {nextRec?.action === "revise" ? "Revise Now →" : "Start Learning →"}
                  </Link>
                  <Link
                    href="/roadmap"
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold border border-primary-300 dark:border-primary-700 text-primary-700 dark:text-primary-300 hover:bg-primary-100/50 transition-colors"
                  >
                    View Roadmap
                  </Link>
                </div>
              </div>
            </section>

            {/* Live Subject-Wise Progress & Weak Concepts */}
            {roadmap && (roadmap.subject_progress.length > 0 || roadmap.items.some((i) => i.category === "needs_revision" || i.category === "weak")) && (
              <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 space-y-3">
                  <h3 className="text-lg font-semibold text-surface-900 dark:text-white">
                    Subject-Wise Mastery Progress
                  </h3>
                  {roadmap.subject_progress.map((sp) => (
                    <div key={sp.subject_code} className="space-y-1">
                      <div className="flex justify-between text-xs font-semibold">
                        <span>{sp.subject_code}</span>
                        <span>{sp.progress_pct}% ({sp.mastered}/{sp.total})</span>
                      </div>
                      <div className="w-full h-2 rounded-full bg-surface-200 dark:bg-surface-800 overflow-hidden">
                        <div className="h-full bg-primary-600" style={{ width: `${sp.progress_pct}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
                <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 space-y-3">
                  <h3 className="text-lg font-semibold text-surface-900 dark:text-white">
                    Revision &amp; Focus Concepts
                  </h3>
                  {roadmap.items.filter((i) => i.category === "needs_revision" || i.category === "weak").length === 0 ? (
                    <p className="text-sm text-surface-500 dark:text-surface-400">
                      No weak or revision concepts flagged right now.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {roadmap.items
                        .filter((i) => i.category === "needs_revision" || i.category === "weak")
                        .slice(0, 4)
                        .map((item) => (
                          <li key={item.concept_label} className="p-3 rounded-xl bg-warning-50 dark:bg-warning-950/30 text-xs">
                            <p className="font-semibold text-surface-900 dark:text-white">{item.concept_label}</p>
                            <p className="text-surface-600 dark:text-surface-400 mt-0.5">{item.reason}</p>
                          </li>
                        ))}
                    </ul>
                  )}
                </div>
              </section>
            )}
          </>
        )}
      </div>
    </>
  );
}
