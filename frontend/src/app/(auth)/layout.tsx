import type { Metadata } from "next";
import Link from "next/link";
import ThemeToggle from "@/components/ui/ThemeToggle";

export const metadata: Metadata = {
  title: "Welcome",
  description: "Sign in or create your EduMentorAI account to start learning.",
};

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen flex flex-col bg-surface-50 dark:bg-[#090a0d] text-surface-900 dark:text-white relative overflow-hidden">
      {/* Subtle golden ambient glow */}
      <div
        className="pointer-events-none fixed inset-0 opacity-60 dark:opacity-100"
        style={{
          background:
            "radial-gradient(circle at 82% 14%, rgba(212,175,55,0.12) 0%, transparent 42%), radial-gradient(circle at 18% 86%, rgba(212,175,55,0.06) 0%, transparent 42%)",
        }}
        aria-hidden="true"
      />

      {/* Minimal Luxury Top Bar */}
      <header className="relative z-20 h-20 px-4 md:px-8 max-w-7xl mx-auto w-full flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg gold-gradient flex items-center justify-center shadow-[0_0_16px_rgba(212,175,55,0.22)]">
            <svg className="w-5 h-5 text-[#0a0a0b]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342" />
            </svg>
          </div>
          <span className="font-serif text-xl font-semibold tracking-tight text-surface-900 dark:text-white">
            Edumentor <span className="gold-text-gradient">AI</span>
          </span>
        </Link>
        <ThemeToggle />
      </header>

      {/* Centered Card */}
      <main className="relative z-10 flex-1 flex items-center justify-center px-4 py-8 md:py-12">
        <div className="w-full max-w-md animate-scale-in">
          <div className="text-center mb-7">
            <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-[#9c7a16] dark:text-[#d4af37] mb-2">
              Personalized Education Platform
            </p>
            <p className="text-sm text-surface-500 dark:text-slate-400">
              Focused learning tailored to your goals
            </p>
          </div>

          <div className="rounded-[2rem] bg-white/95 dark:bg-[#111216]/95 border border-surface-200 dark:border-[#d4af37]/20 backdrop-blur-xl p-7 sm:p-9 shadow-[0_24px_60px_rgba(0,0,0,0.08)] dark:shadow-[0_24px_70px_rgba(0,0,0,0.6)]">
            {children}
          </div>

          <p className="text-center text-xs text-surface-500 dark:text-slate-500 mt-6">
            Private, secure student workspace · EduMentorAI
          </p>
        </div>
      </main>
    </div>
  );
}
