"use client";

/* ============================================
   EduMentorAI — Dashboard Header
   ============================================ */

import Link from "next/link";
import { useAuth } from "@/lib/auth/context";
import ThemeToggle from "@/components/ui/ThemeToggle";

interface HeaderProps {
  title?: string;
}

export default function Header({ title }: HeaderProps) {
  const { user, logout } = useAuth();

  return (
    <header className="sticky top-0 z-30 bg-white/85 dark:bg-surface-900/85 backdrop-blur-md border-b border-surface-200 dark:border-surface-800">
      <div className="flex items-center justify-between px-4 md:px-6 h-16">
        <div className="flex items-center gap-3">
          <Link href="/dashboard" className="md:hidden w-8 h-8 rounded-lg gradient-primary flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342" />
            </svg>
          </Link>
          {title && (
            <h1 className="text-lg md:text-xl font-bold text-surface-900 dark:text-white">
              {title}
            </h1>
          )}
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <ThemeToggle />
          <Link
            href="/profile"
            className="hidden sm:flex w-8 h-8 rounded-full gradient-primary items-center justify-center text-white text-xs font-bold"
            aria-label="Student profile"
            title="Profile"
          >
            {user?.name?.charAt(0)?.toUpperCase() || "?"}
          </Link>
          <button
            type="button"
            onClick={() => logout()}
            className="p-2 rounded-xl text-surface-500 dark:text-surface-400 hover:bg-surface-100 dark:hover:bg-surface-800 transition-colors cursor-pointer"
            aria-label="Sign out"
            title="Sign out"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.75">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9" />
            </svg>
          </button>
        </div>
      </div>
    </header>
  );
}
