"use client";

/* ============================================
   EduMentorAI — Dark Luxury Student Dashboard
   Deep navy (#0a0e14), gold accents (#d4af37 -> #f9d976),
   glassmorphism cards, editorial serif headings, real backend data.
   ============================================ */

import { useState, useEffect, useCallback, useMemo } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth/context";
import Header from "@/components/dashboard/Header";
import GoldProgressBar from "@/components/ui/GoldProgressBar";
import ShimmerButton from "@/components/ui/ShimmerButton";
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
    case "document_uploaded":
      return "Uploaded study document";
    case "document_processed":
      return "Document analyzed and ready";
    case "document_ocr_required":
      return "Scan reading flagged for document";
    case "document_failed":
      return "Document processing failed";
    case "lesson_requested":
      return "Started lesson preparation";
    case "lesson_generated":
      return "Completed new lesson plan";
    case "lesson_completed":
      return "Marked lesson complete";
    case "lesson_followup_answered":
      return "Answered follow-up question";
    case "question_asked":
      return "Asked a study question";
    case "rag_retrieval_performed":
      return "Referenced study notes";
    case "video_generated":
      return "Generated guided video lesson";
    case "assessment_completed":
      return "Completed assessment";
    case "checkpoint_attempted":
      return "Attempted knowledge check";
    case "misconception_detected":
      return "Identified focus area";
    case "recovery_completed":
      return "Completed guided review";
    default:
      return eventType.replace(/_/g, " ");
  }
}

const COURSE_ART_GRADIENTS = [
  "from-[#1b2434] via-[#121926] to-[#0a0e14]",
  "from-[#221d14] via-[#141722] to-[#0a0e14]",
  "from-[#171d2f] via-[#111520] to-[#0a0e14]",
];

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
        // Non-blocking learning roadmap fetch
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const firstName = (dashboard?.user_name || user?.name || "Student").split(" ")[0];
  const profile = dashboard?.profile;

  const masteryStats = useMemo(() => {
    const mastered = roadmap?.summary_counts?.["mastered"] || 0;
    const needsRevision = roadmap?.summary_counts?.["needs_revision"] || 0;
    const totalItems = roadmap?.items?.length || 0;
    const upcoming = roadmap?.items?.filter((i) => i.category === "upcoming").length || 0;
    const pct = totalItems > 0 ? Math.round((mastered / totalItems) * 100) : 0;
    return { mastered, needsRevision, totalItems, upcoming, pct };
  }, [roadmap]);

  const subjectProgressMap = useMemo(() => {
    const map = new Map<string, number>();
    for (const sp of roadmap?.subject_progress || []) {
      map.set(sp.subject_code, sp.progress_pct);
    }
    return map;
  }, [roadmap]);

  // Build real course cards from enrolled subjects, or roadmap/independent tracks
  const courseCards = useMemo(() => {
    const strongSet = new Set(profile?.strong_subjects || []);
    const weakSet = new Set(profile?.weak_subjects || []);
    if (profile?.subject_details && profile.subject_details.length > 0) {
      return profile.subject_details.slice(0, 6).map((subj, idx) => ({
        key: subj.code,
        category: subj.category || (strongSet.has(subj.code) ? "Strong Focus" : weakSet.has(subj.code) ? "Priority Track" : "Curriculum"),
        title: subj.name,
        badge: strongSet.has(subj.code) ? "Strong" : weakSet.has(subj.code) ? "Focus" : "Standard",
        progress: subjectProgressMap.get(subj.code) ?? 0,
        href: `/teaching-room?topic=${encodeURIComponent(subj.name)}`,
        artClass: COURSE_ART_GRADIENTS[idx % COURSE_ART_GRADIENTS.length],
        monogram: subj.name.slice(0, 2).toUpperCase(),
      }));
    }
    if (roadmap?.subject_progress && roadmap.subject_progress.length > 0) {
      return roadmap.subject_progress.slice(0, 6).map((sp, idx) => ({
        key: sp.subject_code,
        category: `${sp.mastered}/${sp.total} Mastered`,
        title: sp.subject_code.replace(/_/g, " "),
        badge: sp.progress_pct >= 80 ? "Strong" : sp.progress_pct > 0 ? "Active" : "Upcoming",
        progress: sp.progress_pct,
        href: `/roadmap`,
        artClass: COURSE_ART_GRADIENTS[idx % COURSE_ART_GRADIENTS.length],
        monogram: sp.subject_code.slice(0, 2).toUpperCase(),
      }));
    }
    return [
      {
        key: "track-learn",
        category: "Library",
        title: "Textbook Library",
        badge: "Browse",
        progress: 0,
        href: "/learn",
        artClass: COURSE_ART_GRADIENTS[0],
        monogram: "TL",
      },
      {
        key: "track-room",
        category: "Guided Study",
        title: "Teaching Room",
        badge: "Active",
        progress: 0,
        href: "/teaching-room",
        artClass: COURSE_ART_GRADIENTS[1],
        monogram: "TR",
      },
      {
        key: "track-roadmap",
        category: "Planning",
        title: "Learning Roadmap",
        badge: "Plan",
        progress: masteryStats.pct,
        href: "/roadmap",
        artClass: COURSE_ART_GRADIENTS[2],
        monogram: "LR",
      },
    ];
  }, [profile, roadmap, subjectProgressMap, masteryStats.pct]);

  const revisionItems = useMemo(
    () =>
      (roadmap?.items || [])
        .filter((i) => i.category === "needs_revision" || i.category === "weak")
        .slice(0, 3),
    [roadmap]
  );

  return (
    <>
      <Header title="Dashboard" />
      <div className="max-w-7xl mx-auto px-4 md:px-8 py-8 md:py-10 space-y-10">
        {/* ─── Hero Section: Gold Mesh Glassmorphism ─── */}
        <section className="stagger-in stagger-1 relative overflow-hidden rounded-[3rem] glass-luxury gold-mesh-hero p-8 md:p-12 lg:p-14">
          <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-center">
            {/* Left Content */}
            <div className="lg:col-span-7 space-y-6">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
                {profile?.onboarding_completed
                  ? profile.education_level === "others"
                    ? "Independent Learning Studio"
                    : `${formatClassLabel(profile.education_level)} · ${formatBoardLabel(profile.board)}`
                  : "Personalized Learning Sanctuary"}
              </p>

              <h2 className="font-serif text-4xl sm:text-5xl font-semibold tracking-tight leading-[1.1] text-surface-900 dark:text-white">
                Welcome back,{" "}
                <span className="gold-text-gradient">{firstName}</span>
              </h2>

              <p className="text-sm md:text-base text-surface-600 dark:text-slate-300 max-w-xl leading-relaxed">
                {profile?.onboarding_completed
                  ? profile.education_level === "others"
                    ? "Your personalized study workspace is ready for custom topics, notes, and guided practice."
                    : `Continuing your curriculum pathway for ${formatClassLabel(profile.education_level)} · ${formatBoardLabel(profile.board)}${profile.board_region ? ` (${profile.board_region})` : ""}.`
                  : "Complete your learning profile to tailor subjects, textbooks, and study milestones to your academic goals."}
              </p>

              <div className="flex flex-wrap items-center gap-3.5 pt-2">
                <ShimmerButton href="/teaching-room">
                  Start Learning
                  <span aria-hidden="true">→</span>
                </ShimmerButton>
                <Link
                  href={profile?.onboarding_completed ? "/roadmap" : "/onboarding"}
                  className="inline-flex items-center justify-center rounded-full px-7 py-3.5 text-sm font-semibold tracking-wide border border-surface-300 dark:border-white/15 text-surface-800 dark:text-white hover:border-[#d4af37]/60 hover:text-[#b8921f] dark:hover:text-[#f9d976] transition-all duration-300 hover:-translate-y-0.5"
                >
                  {profile?.onboarding_completed ? "View Roadmap" : "Complete Onboarding"}
                </Link>
              </div>
            </div>

            {/* Right Nested Glass Card: Course Progress */}
            <div className="lg:col-span-5">
              <div className="rounded-[2rem] glass-luxury p-7 space-y-5 border border-surface-200 dark:border-white/10">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-surface-500 dark:text-slate-400">
                      Course Progress
                    </p>
                    <p className="font-serif text-xl font-semibold text-surface-900 dark:text-white mt-1">
                      {nextRec?.concept_label || "Overall Mastery"}
                    </p>
                  </div>
                  <span className="font-serif text-3xl font-bold gold-text-gradient tabular-nums">
                    {masteryStats.pct}%
                  </span>
                </div>

                <GoldProgressBar
                  value={masteryStats.pct}
                  ariaLabel="Overall course mastery progress"
                />

                <div className="grid grid-cols-3 gap-3 pt-2 border-t border-surface-200 dark:border-white/[0.08] text-center">
                  <div>
                    <p className="text-lg font-bold text-surface-900 dark:text-white tabular-nums">
                      {masteryStats.mastered}
                    </p>
                    <p className="text-[10px] uppercase tracking-[0.14em] text-slate-500">
                      Mastered
                    </p>
                  </div>
                  <div>
                    <p className="text-lg font-bold text-[#b8921f] dark:text-[#f9d976] tabular-nums">
                      {masteryStats.needsRevision}
                    </p>
                    <p className="text-[10px] uppercase tracking-[0.14em] text-slate-500">
                      Revision
                    </p>
                  </div>
                  <div>
                    <p className="text-lg font-bold text-surface-900 dark:text-white tabular-nums">
                      {masteryStats.upcoming}
                    </p>
                    <p className="text-[10px] uppercase tracking-[0.14em] text-slate-500">
                      Upcoming
                    </p>
                  </div>
                </div>
              </div>
            </div>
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
            {/* ─── 4-Column Stats Grid ─── */}
            <section className="stagger-in stagger-2 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {[
                {
                  label: "Class / Level",
                  value: formatClassLabel(profile?.education_level),
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342" />
                  ),
                },
                {
                  label: "Curriculum Board",
                  value:
                    profile?.education_level === "others"
                      ? "Independent"
                      : formatBoardLabel(profile?.board),
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
                  ),
                },
                {
                  label: "Enrolled Subjects",
                  value: String(dashboard?.total_subjects ?? 0),
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z" />
                  ),
                },
                {
                  label: "Strong / Focus",
                  value: `${dashboard?.strong_count ?? 0} / ${dashboard?.weak_count ?? 0}`,
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 013 19.875v-6.75zM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V8.625zM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V4.125z" />
                  ),
                },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-3xl glass-luxury glass-luxury-hover p-6 flex items-center gap-4"
                >
                  <div className="w-12 h-12 rounded-2xl bg-surface-100 dark:bg-white/5 border border-surface-200 dark:border-white/[0.06] flex items-center justify-center flex-shrink-0">
                    <svg
                      className="w-5 h-5 text-[#b8921f] dark:text-[#d4af37]"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                      strokeWidth="1.75"
                    >
                      {stat.icon}
                    </svg>
                  </div>
                  <div className="min-w-0">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500 truncate">
                      {stat.label}
                    </p>
                    <p className="text-2xl font-bold text-surface-900 dark:text-white mt-0.5 tabular-nums truncate">
                      {stat.value}
                    </p>
                  </div>
                </div>
              ))}
            </section>

            {/* ─── 3-Column Course Grid ─── */}
            <section className="stagger-in stagger-3 space-y-5">
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
                    Curated Modules
                  </p>
                  <h3 className="font-serif text-2xl md:text-3xl font-semibold text-surface-900 dark:text-white mt-1">
                    Your Learning Tracks
                  </h3>
                </div>
                <Link
                  href="/learn"
                  className="text-xs font-semibold uppercase tracking-[0.15em] text-surface-500 dark:text-slate-400 hover:text-[#b8921f] dark:hover:text-[#f9d976] transition-colors"
                >
                  Explore Library →
                </Link>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {courseCards.map((card) => (
                  <Link
                    key={card.key}
                    href={card.href}
                    className="group flex flex-col overflow-hidden rounded-[2.5rem] glass-luxury glass-luxury-hover"
                  >
                    {/* Top Visual Half */}
                    <div className="relative h-44 overflow-hidden bg-[#0e131b]">
                      <div
                        className={`absolute inset-0 bg-gradient-to-br ${card.artClass} opacity-60 transition-all duration-700 ease-out group-hover:scale-105 group-hover:opacity-100`}
                      />
                      <div
                        className="absolute inset-0 opacity-40 transition-opacity duration-500 group-hover:opacity-70"
                        style={{
                          backgroundImage:
                            "radial-gradient(circle at 75% 25%, rgba(212,175,55,0.22) 0%, transparent 50%)",
                        }}
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-[#0a0e14] via-[#0a0e14]/40 to-transparent" />
                      <span className="absolute top-6 left-6 px-3 py-1 rounded-full text-[10px] font-semibold uppercase tracking-[0.16em] bg-white/10 backdrop-blur-md text-[#f9d976] border border-[#d4af37]/30">
                        {card.badge}
                      </span>
                      <span className="absolute bottom-4 right-6 font-serif text-5xl font-bold text-white/10 select-none transition-transform duration-700 group-hover:scale-110">
                        {card.monogram}
                      </span>
                    </div>

                    {/* Bottom Content Half */}
                    <div className="p-8 lg:p-10 flex-1 flex flex-col justify-between gap-6">
                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#b8921f] dark:text-[#d4af37]">
                          {card.category}
                        </p>
                        <h4 className="text-xl font-bold text-surface-900 dark:text-white mt-2 group-hover:text-[#b8921f] dark:group-hover:text-[#f9d976] transition-colors">
                          {card.title}
                        </h4>
                      </div>

                      <div className="space-y-2">
                        <div className="flex justify-between text-[11px] font-medium text-surface-500 dark:text-slate-400">
                          <span>Progress</span>
                          <span className="tabular-nums">{card.progress}%</span>
                        </div>
                        <div className="w-full h-[3px] rounded-full bg-surface-200 dark:bg-white/10 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-surface-900 dark:bg-white transition-all duration-1000"
                            style={{ width: `${Math.max(4, card.progress)}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            </section>

            {/* ─── 8:4 Split: Activity & Discussion + Gold Milestone Card ─── */}
            <section className="stagger-in stagger-4 grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
              {/* Left 8 Columns: Recent Learning Activity & Focus */}
              <div className="lg:col-span-8 space-y-4">
                <div className="flex items-end justify-between gap-4">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
                      Timeline
                    </p>
                    <h3 className="font-serif text-2xl font-semibold text-surface-900 dark:text-white mt-1">
                      Recent Activity &amp; Focus
                    </h3>
                  </div>
                  <Link
                    href="/mastery"
                    className="text-xs font-semibold uppercase tracking-[0.15em] text-surface-500 dark:text-slate-400 hover:text-[#b8921f] dark:hover:text-[#f9d976] transition-colors"
                  >
                    Topic Mastery →
                  </Link>
                </div>

                <div className="space-y-3">
                  {revisionItems.map((item) => (
                    <Link
                      key={item.concept_label}
                      href={`/teaching-room?topic=${encodeURIComponent(item.concept_label)}`}
                      className="group rounded-3xl glass-luxury glass-luxury-hover p-5 flex items-center gap-4"
                    >
                      <div className="w-12 h-12 rounded-full bg-amber-50 dark:bg-[#d4af37]/15 border border-[#d4af37]/30 flex items-center justify-center text-[#b8921f] dark:text-[#f9d976] font-serif font-bold text-sm flex-shrink-0">
                        {item.concept_label.slice(0, 2).toUpperCase()}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-semibold text-surface-900 dark:text-white group-hover:text-[#b8921f] dark:group-hover:text-[#f9d976] transition-colors truncate">
                          {item.concept_label}
                        </p>
                        <p className="text-xs text-surface-500 dark:text-slate-400 truncate mt-0.5">
                          {item.reason}
                        </p>
                      </div>
                      <span className="px-3 py-1 rounded-full text-[10px] font-semibold uppercase tracking-[0.14em] bg-amber-50 dark:bg-[#d4af37]/15 text-[#9c7a16] dark:text-[#f9d976] whitespace-nowrap">
                        Revise
                      </span>
                    </Link>
                  ))}

                  {!dashboard?.recent_activity?.length ? (
                    <div className="rounded-3xl glass-luxury p-8 text-center">
                      <p className="text-sm text-surface-500 dark:text-slate-400">
                        No recent activity recorded yet. Start a lesson in the Teaching Room to build your timeline.
                      </p>
                    </div>
                  ) : (
                    dashboard.recent_activity.slice(0, 5).map((ev) => {
                      const title = formatEventTitle(ev.event_type);
                      return (
                        <div
                          key={ev.id}
                          className="group rounded-3xl glass-luxury glass-luxury-hover p-5 flex items-center gap-4"
                        >
                          <div className="w-12 h-12 rounded-full bg-surface-100 dark:bg-white/5 border border-surface-200 dark:border-white/10 flex items-center justify-center text-[#b8921f] dark:text-[#d4af37] font-serif font-semibold text-sm flex-shrink-0">
                            {title.charAt(0).toUpperCase()}
                          </div>
                          <div className="flex-1 min-w-0">
                            <p className="font-semibold text-sm text-surface-900 dark:text-white group-hover:text-[#b8921f] dark:group-hover:text-[#f9d976] transition-colors truncate">
                              {title}
                            </p>
                            <p className="text-xs text-surface-500 dark:text-slate-500 mt-0.5">
                              {new Date(ev.created_at).toLocaleDateString(undefined, {
                                month: "short",
                                day: "numeric",
                                year: "numeric",
                              })}
                            </p>
                          </div>
                          <span className="w-2 h-2 rounded-full bg-[#d4af37] flex-shrink-0" />
                        </div>
                      );
                    })
                  )}
                </div>
              </div>

              {/* Right 4 Columns: Standout Gold-Gradient Milestone Card */}
              <div className="lg:col-span-4">
                <div className="h-full rounded-[2.5rem] gold-gradient p-8 flex flex-col justify-between text-[#0a0e14] shadow-[0_18px_48px_rgba(212,175,55,0.2)]">
                  <div className="space-y-4">
                    <p className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#0a0e14]/70">
                      Next Milestone
                    </p>
                    <h3 className="font-serif text-3xl font-bold leading-tight text-[#0a0e14]">
                      {nextRec?.concept_label || "Begin Your Mastery Journey"}
                    </h3>
                    <p className="text-sm text-[#0a0e14]/80 leading-relaxed">
                      {nextRec?.reason ||
                        dashboard?.recommendations_message ||
                        "Step into your personalized Teaching Room to unlock guided lessons, practice checks, and mastery tracking."}
                    </p>

                    <div className="pt-4 border-t border-[#0a0e14]/15 grid grid-cols-2 gap-4 text-left">
                      <div>
                        <p className="text-2xl font-bold tabular-nums text-[#0a0e14]">
                          {masteryStats.mastered}
                        </p>
                        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#0a0e14]/65">
                          Concepts Mastered
                        </p>
                      </div>
                      <div>
                        <p className="text-2xl font-bold tabular-nums text-[#0a0e14]">
                          {masteryStats.needsRevision}
                        </p>
                        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#0a0e14]/65">
                          Need Revision
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="pt-8 space-y-2.5">
                    <Link
                      href={
                        nextRec?.concept_label
                          ? `/teaching-room?topic=${encodeURIComponent(nextRec.concept_label)}`
                          : "/teaching-room"
                      }
                      className="w-full inline-flex items-center justify-center gap-2 rounded-full bg-[#0a0e14] text-white px-6 py-3.5 text-sm font-semibold tracking-wide hover:bg-[#141b26] transition-all duration-200 hover:-translate-y-0.5"
                    >
                      {nextRec?.action === "revise" ? "Revise Concept →" : "Continue Milestone →"}
                    </Link>
                    <Link
                      href="/roadmap"
                      className="w-full inline-flex items-center justify-center rounded-full border border-[#0a0e14]/30 text-[#0a0e14] px-6 py-2.5 text-xs font-bold uppercase tracking-[0.15em] hover:bg-[#0a0e14]/10 transition-colors"
                    >
                      Open Full Roadmap
                    </Link>
                  </div>
                </div>
              </div>
            </section>
          </>
        )}
      </div>
    </>
  );
}
