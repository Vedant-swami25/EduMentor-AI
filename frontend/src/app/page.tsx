"use client";

/* ============================================
   EduMentorAI — Public Landing Page
   Unified Dark Luxury design system with full Light / Dark / System support.
   Zero internal AI provider or architecture details.
   ============================================ */

import Link from "next/link";
import { useAuth } from "@/lib/auth/context";
import ThemeToggle from "@/components/ui/ThemeToggle";

const HIGHLIGHTS = [
  {
    label: "Curriculum",
    title: "Structured Around Your Board",
    description:
      "CBSE, ICSE, and State Board onboarding, organized subjects, and clear chapter-to-concept navigation.",
  },
  {
    label: "Study Library",
    title: "Learn From Your Own Material",
    description:
      "Upload PDFs, notes, slides, and textbook photos to get clear lessons with page references.",
  },
  {
    label: "Voice & Video",
    title: "Natural Narrated Explanations",
    description:
      "Listen to voice-based explanations and watch visual walkthroughs in English, Hindi, and Hinglish.",
  },
  {
    label: "Mastery & Plans",
    title: "Assessments & Adaptive Roadmaps",
    description:
      "Practice checkpoints, mistake guidance, real progress charts, and daily plans tuned to your pace.",
  },
];

export default function LandingPage() {
  const { isAuthenticated, isLoading } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-surface-50 dark:bg-[#0a0e14] text-surface-900 dark:text-white">
      {/* Header */}
      <header
        className="sticky top-0 z-30 h-20 border-b border-surface-200 dark:border-white/[0.08] bg-white/85 dark:bg-[#0a0e14]/75"
        style={{ backdropFilter: "blur(20px)", WebkitBackdropFilter: "blur(20px)" }}
      >
        <div className="max-w-7xl mx-auto px-4 md:px-8 h-full flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg gold-gradient flex items-center justify-center shadow-[0_0_16px_rgba(212,175,55,0.25)]">
              <svg className="w-5 h-5 text-[#0a0e14]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342" />
              </svg>
            </div>
            <span className="font-serif text-xl font-semibold tracking-tight">
              Edumentor <span className="gold-text-gradient">AI</span>
            </span>
          </Link>

          <nav className="flex items-center gap-2 sm:gap-3">
            <ThemeToggle />
            {!isLoading && isAuthenticated ? (
              <Link
                href="/dashboard"
                className="shimmer-btn px-5 py-2.5 rounded-full text-sm font-semibold text-[#0a0e14]"
              >
                Go to Dashboard
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="px-4 py-2 rounded-full text-sm font-medium text-surface-700 dark:text-slate-200 hover:bg-surface-100 dark:hover:bg-white/5 transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  href="/register"
                  className="shimmer-btn px-5 py-2.5 rounded-full text-sm font-semibold text-[#0a0e14]"
                >
                  Get Started
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      {/* Hero */}
      <main className="flex-1">
        <section className="py-16 md:py-24 px-4 md:px-8">
          <div className="max-w-6xl mx-auto rounded-[3rem] glass-luxury gold-mesh-hero p-8 md:p-16 text-center stagger-in">
            <span className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full text-[11px] font-semibold uppercase tracking-[0.2em] border border-[#d4af37]/30 bg-amber-50/70 dark:bg-[#d4af37]/10 text-[#9c7a16] dark:text-[#f9d976] mb-6">
              CBSE · ICSE · State Board · Independent Learners
            </span>
            <h1 className="font-serif text-4xl sm:text-5xl md:text-6xl font-semibold tracking-tight leading-tight mb-6 text-surface-900 dark:text-white">
              Personalized Learning Built Around{" "}
              <span className="gold-text-gradient">Your Curriculum</span>
            </h1>
            <p className="text-base sm:text-lg text-surface-600 dark:text-slate-300 max-w-2xl mx-auto mb-10 leading-relaxed">
              Set up your class, board, and subjects in minutes. Understand every concept deeply with guided lessons, your own study materials, voice explanations, and adaptive roadmaps.
            </p>
            <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
              <Link
                href={isAuthenticated ? "/dashboard" : "/register"}
                className="w-full sm:w-auto shimmer-btn px-8 py-3.5 rounded-full text-base font-semibold text-[#0a0e14]"
              >
                {isAuthenticated ? "Open Dashboard" : "Create Free Account"}
              </Link>
              <Link
                href={isAuthenticated ? "/learn" : "/login"}
                className="w-full sm:w-auto px-8 py-3.5 rounded-full text-base font-semibold border border-surface-300 dark:border-white/15 glass-luxury text-surface-800 dark:text-white hover:border-[#d4af37]/50 transition-colors"
              >
                {isAuthenticated ? "Explore Curriculum" : "Sign In"}
              </Link>
            </div>
          </div>
        </section>

        {/* Highlights */}
        <section className="py-12 md:py-16 px-4 md:px-8 max-w-7xl mx-auto stagger-in stagger-2">
          <div className="text-center mb-10">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37] mb-2">
              Designed for Students
            </p>
            <h2 className="font-serif text-3xl md:text-4xl font-semibold text-surface-900 dark:text-white mb-3">
              Intelligent Teaching That Adapts to You
            </h2>
            <p className="text-sm md:text-base text-surface-500 dark:text-slate-400 max-w-2xl mx-auto">
              Clear explanations, structured practice, and steady progress tracking — all in one calm workspace.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
            {HIGHLIGHTS.map((item) => (
              <div
                key={item.label}
                className="rounded-3xl glass-luxury glass-luxury-hover p-6 space-y-3"
              >
                <span className="inline-block px-3 py-1 rounded-full text-[11px] font-semibold uppercase tracking-wider bg-amber-50 dark:bg-[#d4af37]/10 text-[#9c7a16] dark:text-[#f9d976]">
                  {item.label}
                </span>
                <h3 className="font-semibold text-surface-900 dark:text-white">
                  {item.title}
                </h3>
                <p className="text-sm text-surface-600 dark:text-slate-400 leading-relaxed">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-surface-200 dark:border-white/[0.08] py-6 px-4 md:px-8 text-center text-xs text-surface-500 dark:text-slate-400">
        EduMentorAI · Personalized Education Platform
      </footer>
    </div>
  );
}
