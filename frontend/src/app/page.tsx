"use client";

/* ============================================
   EduMentorAI — Public Landing Page
   ============================================ */

import Link from "next/link";
import { useAuth } from "@/lib/auth/context";
import ThemeToggle from "@/components/ui/ThemeToggle";

const PHASES = [
  {
    phase: "Phase 1 · Live",
    title: "Curriculum & Student Foundation",
    description:
      "Secure accounts, CBSE / ICSE / State Board onboarding, dynamic subjects, and structured curriculum navigation.",
    active: true,
  },
  {
    phase: "Phase 2 · Planned",
    title: "AI Teaching & Document RAG",
    description:
      "Personalized lessons and grounded document Q&A powered by NVIDIA Nemotron 3 Ultra and Mistral.",
    active: false,
  },
  {
    phase: "Phase 3 · Planned",
    title: "Multilingual AI Teacher Videos",
    description:
      "Expressive voice narration, avatar instruction, and subject-specific visuals across Indian languages.",
    active: false,
  },
  {
    phase: "Phase 4–5 · Planned",
    title: "Mastery, Assessment & Roadmaps",
    description:
      "Adaptive evaluations, misconception recovery, concept-graph prerequisites, and personalized study plans.",
    active: false,
  },
];

export default function LandingPage() {
  const { isAuthenticated, isLoading } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-surface-50 dark:bg-surface-950 text-surface-900 dark:text-surface-100">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-surface-200 dark:border-surface-800 bg-white/80 dark:bg-surface-950/80 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-4 md:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl gradient-primary flex items-center justify-center shadow-sm">
              <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342" />
              </svg>
            </div>
            <span className="text-lg font-bold tracking-tight">
              EduMentor<span className="text-primary-600 dark:text-primary-400">AI</span>
            </span>
          </Link>

          <nav className="flex items-center gap-2 sm:gap-3">
            <ThemeToggle />
            {!isLoading && isAuthenticated ? (
              <Link
                href="/dashboard"
                className="px-4 py-2 rounded-xl text-sm font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors"
              >
                Go to Dashboard
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="px-3.5 py-2 rounded-xl text-sm font-medium text-surface-700 dark:text-surface-200 hover:bg-surface-100 dark:hover:bg-surface-800 transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  href="/register"
                  className="px-4 py-2 rounded-xl text-sm font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors shadow-sm"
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
        <section className="relative overflow-hidden py-16 md:py-24 px-4 md:px-6">
          <div className="max-w-5xl mx-auto text-center">
            <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-primary-50 text-primary-700 dark:bg-primary-950 dark:text-primary-300 border border-primary-200 dark:border-primary-800 mb-6">
              Phase 1 Foundation · CBSE, ICSE, State Board &amp; Independent Learners
            </span>
            <h1 className="text-4xl sm:text-5xl md:text-6xl font-bold tracking-tight text-surface-900 dark:text-white leading-tight mb-6">
              Personalized Learning Built Around{" "}
              <span className="text-gradient">Your Curriculum</span>
            </h1>
            <p className="text-base sm:text-lg text-surface-600 dark:text-surface-300 max-w-2xl mx-auto mb-10">
              Set up your class, board, and subjects in minutes. Browse a structured hierarchy
              from Board to Concept — ready for future AI teaching, assessments, and adaptive roadmaps.
            </p>
            <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
              <Link
                href={isAuthenticated ? "/dashboard" : "/register"}
                className="w-full sm:w-auto px-8 py-3.5 rounded-xl text-base font-semibold bg-primary-600 text-white hover:bg-primary-700 shadow-lg shadow-primary-600/20 transition-all"
              >
                {isAuthenticated ? "Open Student Dashboard" : "Create Free Account"}
              </Link>
              <Link
                href={isAuthenticated ? "/learn" : "/login"}
                className="w-full sm:w-auto px-8 py-3.5 rounded-xl text-base font-semibold border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-900 text-surface-800 dark:text-surface-100 hover:bg-surface-100 dark:hover:bg-surface-800 transition-all"
              >
                {isAuthenticated ? "Explore Curriculum" : "Sign In"}
              </Link>
            </div>
          </div>
        </section>

        {/* Platform Highlights */}
        <section className="py-12 md:py-16 px-4 md:px-6 border-t border-surface-200 dark:border-surface-800 bg-white/50 dark:bg-surface-900/40">
          <div className="max-w-6xl mx-auto">
            <h2 className="text-2xl md:text-3xl font-bold text-center mb-3">
              Built on a Five-Phase Architecture
            </h2>
            <p className="text-sm md:text-base text-surface-500 dark:text-surface-400 text-center max-w-2xl mx-auto mb-10">
              Phase 1 delivers a clean, verified student foundation. Later AI capabilities plug in cleanly without rewrites.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
              {PHASES.map((item) => (
                <div
                  key={item.phase}
                  className={`rounded-2xl border p-6 transition-all ${
                    item.active
                      ? "border-primary-300 dark:border-primary-700 bg-white dark:bg-surface-900 shadow-sm"
                      : "border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-900/50"
                  }`}
                >
                  <span
                    className={`inline-block px-2.5 py-1 rounded-full text-xs font-semibold mb-3 ${
                      item.active
                        ? "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300"
                        : "bg-surface-200 text-surface-600 dark:bg-surface-800 dark:text-surface-400"
                    }`}
                  >
                    {item.phase}
                  </span>
                  <h3 className="font-semibold text-surface-900 dark:text-white mb-2">
                    {item.title}
                  </h3>
                  <p className="text-sm text-surface-600 dark:text-surface-400 leading-relaxed">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-surface-200 dark:border-surface-800 py-6 px-4 md:px-6 text-center text-xs text-surface-500 dark:text-surface-400">
        EduMentorAI · Personalized Education Platform (Phase 1 Foundation)
      </footer>
    </div>
  );
}
