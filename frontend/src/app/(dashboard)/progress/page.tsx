"use client";

/* ============================================
   EduMentorAI — Learning Progress Dashboard (/progress)
   100% real backend data from /api/v1/student/progress/overview.
   Zero fabricated metrics. Full Light / Dark / System support.
   ============================================ */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import GoldProgressBar from "@/components/ui/GoldProgressBar";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import {
  getProgressOverview,
  type ProgressOverviewPayload,
} from "@/lib/api/intelligence";

const EVENT_LABELS: Record<string, string> = {
  account_created: "Account created",
  user_logged_in: "Signed in",
  onboarding_completed: "Profile setup completed",
  profile_updated: "Profile updated",
  lesson_generated: "Started a personalized lesson",
  lesson_completed: "Completed a lesson",
  document_uploaded: "Added study material",
  document_processed: "Study material organized",
  checkpoint_attempted: "Answered a lesson checkpoint",
  assessment_completed: "Completed a practice assessment",
  recovery_needs_revision: "Marked a topic for calm revision",
  video_generated: "Created a narrated lesson video",
};

function friendlyEventLabel(type: string): string {
  return EVENT_LABELS[type] || "Learning activity recorded";
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      day: "numeric",
      month: "short",
    });
  } catch {
    return "";
  }
}

export default function ProgressPage() {
  const [data, setData] = useState<ProgressOverviewPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getProgressOverview();
      setData(res);
    } catch {
      setError("We couldn't load your progress right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    getProgressOverview()
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError("We couldn't load your progress right now. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const maxWeekly = Math.max(
    1,
    ...(data?.weekly_activity || []).map((d) => d.count)
  );
  const hasAnyActivity = Boolean(
    data &&
      (data.lessons_total > 0 ||
        data.assessments_taken > 0 ||
        data.documents_count > 0 ||
        data.mastery.total_events > 0)
  );

  return (
    <>
      <Header title="Progress" />
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-7xl mx-auto space-y-8 stagger-in">
        {loading ? (
          <LoadingSpinner size="md" label="Loading your progress…" className="py-16" />
        ) : error ? (
          <div className="rounded-3xl glass-luxury p-8">
            <ErrorState title="Could not load progress" message={error} onRetry={load} />
          </div>
        ) : !data ? (
          <div className="rounded-3xl glass-luxury p-8">
            <EmptyState
              title="No progress data yet"
              message="Start a lesson or upload your study materials to track your academic journey."
            />
          </div>
        ) : (
          <>
            {/* Hero Summary */}
            <section className="rounded-[2.5rem] glass-luxury gold-mesh-hero p-6 md:p-10 grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
              <div className="lg:col-span-2 space-y-3">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
                  Your Learning Progress
                </p>
                <h2 className="font-serif text-3xl md:text-4xl font-semibold text-surface-900 dark:text-white tracking-tight">
                  {hasAnyActivity
                    ? "Steady progress builds lasting mastery."
                    : "Your journey begins with one lesson."}
                </h2>
                <p className="text-sm text-surface-600 dark:text-slate-300 max-w-xl">
                  Every lesson you finish, question you attempt, and assessment you review updates your real progress automatically.
                </p>
              </div>
              <div className="rounded-3xl glass-luxury p-6 space-y-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-xs uppercase tracking-wider text-surface-500 dark:text-slate-400">
                    Overall Mastery
                  </span>
                  <span className="text-2xl font-bold gold-text-gradient">
                    {data.overall_progress_pct}%
                  </span>
                </div>
                <GoldProgressBar value={data.overall_progress_pct} />
                <p className="text-xs text-surface-500 dark:text-slate-400">
                  {data.mastery.summary_counts["mastered"] || 0} mastered ·{" "}
                  {data.mastery.summary_counts["needs_revision"] || 0} for revision
                </p>
              </div>
            </section>

            {/* 4 Key Metrics */}
            <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                {
                  label: "Lessons Completed",
                  value: `${data.lessons_completed}/${data.lessons_total}`,
                },
                {
                  label: "Average Score",
                  value:
                    data.average_assessment_score !== null
                      ? `${data.average_assessment_score}%`
                      : "—",
                },
                {
                  label: "Current Streak",
                  value:
                    data.current_streak_days > 0
                      ? `${data.current_streak_days} day${data.current_streak_days === 1 ? "" : "s"}`
                      : "0 days",
                },
                {
                  label: "Study Materials",
                  value: `${data.documents_count} · ${data.videos_count ?? 0} videos`,
                },
              ].map((stat) => (
                <div key={stat.label} className="rounded-3xl glass-luxury glass-luxury-hover p-5">
                  <p className="text-[11px] uppercase tracking-wider text-surface-500 dark:text-slate-400">
                    {stat.label}
                  </p>
                  <p className="text-2xl font-bold text-surface-900 dark:text-white mt-2">
                    {stat.value}
                  </p>
                </div>
              ))}
            </section>

            {/* Weekly Activity + Subject Progress */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-3xl glass-luxury p-6 space-y-5">
                <div className="flex items-center justify-between">
                  <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                    Weekly Activity
                  </h3>
                  <span className="text-xs text-surface-500 dark:text-slate-400">
                    Last 7 days
                  </span>
                </div>
                <div className="grid grid-cols-7 gap-2 items-end h-40 pt-4">
                  {data.weekly_activity.map((day) => {
                    const heightPct = day.count > 0 ? Math.max(16, (day.count / maxWeekly) * 100) : 6;
                    return (
                      <div key={day.date} className="flex flex-col items-center gap-2 h-full justify-end">
                        <span className="text-[11px] font-semibold text-surface-600 dark:text-slate-300">
                          {day.count > 0 ? day.count : ""}
                        </span>
                        <div className="w-full max-w-[36px] flex-1 flex items-end">
                          <div
                            className={`w-full rounded-t-xl transition-all ${
                              day.count > 0
                                ? "gold-progress-fill"
                                : "bg-surface-200 dark:bg-white/10"
                            }`}
                            style={{ height: `${heightPct}%` }}
                            title={`${day.label}: ${day.count} activities`}
                          />
                        </div>
                        <span className="text-[11px] text-surface-500 dark:text-slate-400">
                          {day.label}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="rounded-3xl glass-luxury p-6 space-y-4">
                <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                  Subject-Wise Progress
                </h3>
                {data.subject_progress.length === 0 ? (
                  <EmptyState
                    title="No subject progress yet"
                    message="Complete onboarding and start lessons to see progress by subject."
                  />
                ) : (
                  <div className="space-y-4">
                    {data.subject_progress.map((sp) => (
                      <div key={sp.subject_code} className="space-y-1.5">
                        <div className="flex items-center justify-between text-xs font-semibold">
                          <span className="text-surface-900 dark:text-white">{sp.subject_code}</span>
                          <span className="text-[#b8921f] dark:text-[#d4af37]">
                            {sp.progress_pct}% ({sp.mastered}/{sp.total})
                          </span>
                        </div>
                        <GoldProgressBar value={sp.progress_pct} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>

            {/* Assessments & Recommendations */}
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 rounded-3xl glass-luxury p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                    Assessment History
                  </h3>
                  <Link
                    href="/assessment"
                    className="text-xs font-semibold text-[#b8921f] dark:text-[#d4af37] hover:underline"
                  >
                    Take Assessment →
                  </Link>
                </div>
                {data.assessment_history.length === 0 ? (
                  <EmptyState
                    title="No assessments completed yet"
                    message="Practice assessments measure your understanding and highlight what to revise next."
                  />
                ) : (
                  <div className="space-y-2.5">
                    {data.assessment_history.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between p-3.5 rounded-2xl border border-surface-200 dark:border-white/[0.08] bg-white/60 dark:bg-white/[0.02]"
                      >
                        <div>
                          <p className="text-sm font-semibold text-surface-900 dark:text-white">
                            {item.total_score}/{item.max_score} marks
                          </p>
                          <p className="text-xs text-surface-500 dark:text-slate-400">
                            {formatDate(item.evaluated_at)}
                          </p>
                        </div>
                        <span className="text-lg font-bold gold-text-gradient">
                          {item.percentage}%
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-3xl gold-gradient p-6 text-[#0a0e14] space-y-4">
                <h3 className="font-serif text-xl font-semibold">Recommended Next</h3>
                {data.recommendations.length === 0 ? (
                  <p className="text-sm opacity-85">
                    Open the Teaching Room to start your next topic and build personalized recommendations.
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {data.recommendations.map((rec) => (
                      <li key={rec.concept_label} className="bg-[#0a0e14]/10 rounded-2xl p-3">
                        <Link
                          href={`/teaching-room?topic=${encodeURIComponent(rec.concept_label)}`}
                          className="block"
                        >
                          <p className="text-sm font-bold">{rec.concept_label}</p>
                          <p className="text-xs opacity-80 mt-0.5 line-clamp-2">
                            ~{rec.estimated_minutes} min · {rec.reason}
                          </p>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
                <Link
                  href="/roadmap"
                  className="inline-block w-full text-center px-4 py-2.5 rounded-full bg-[#0a0e14] text-white text-xs font-semibold hover:opacity-90 transition-opacity"
                >
                  Open Full Roadmap
                </Link>
              </div>
            </section>

            {/* Recent Activity */}
            <section className="rounded-3xl glass-luxury p-6 space-y-4">
              <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
                Recent Learning History
              </h3>
              {data.recent_activity.length === 0 ? (
                <EmptyState
                  title="No recent activity"
                  message="Your study timeline will appear here as you learn."
                />
              ) : (
                <ul className="divide-y divide-surface-200 dark:divide-white/[0.08]">
                  {data.recent_activity.map((ev) => (
                    <li
                      key={ev.id}
                      className="flex items-center justify-between py-3 text-sm"
                    >
                      <span className="text-surface-800 dark:text-slate-200">
                        {friendlyEventLabel(ev.event_type)}
                      </span>
                      <span className="text-xs text-surface-500 dark:text-slate-400">
                        {formatDate(ev.created_at)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </div>
    </>
  );
}
