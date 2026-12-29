"use client";

/* ============================================
   EduMentorAI — Luxury Glass Header Navigation
   Fixed/sticky h-20 bar with blur(20px), editorial brand,
   uppercase tracked center links, rounded search & 36px avatar
   ============================================ */

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth/context";
import ThemeToggle from "@/components/ui/ThemeToggle";

interface HeaderProps {
  title?: string;
}

const CENTER_LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/learn", label: "Learn" },
  { href: "/teaching-room", label: "Studio" },
  { href: "/roadmap", label: "Roadmap" },
];

export default function Header({ title }: HeaderProps) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [search, setSearch] = useState("");

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    const q = search.trim();
    if (!q) return;
    router.push(`/learn?q=${encodeURIComponent(q)}`);
  }

  return (
    <header
      className="sticky top-0 z-30 h-20 bg-white/85 dark:bg-[#090a0d]/80 border-b border-surface-200 dark:border-white/[0.08]"
      style={{
        backdropFilter: "blur(20px)",
        WebkitBackdropFilter: "blur(20px)",
      }}
    >
      <div className="max-w-7xl mx-auto flex items-center justify-between gap-4 px-4 md:px-8 h-full">
        {/* Left: Gold Icon + BespokeSerif Brand / Page Title */}
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/dashboard"
            className="w-9 h-9 rounded-lg gold-gradient flex items-center justify-center shadow-[0_0_16px_rgba(212,175,55,0.25)] flex-shrink-0"
            aria-label="EduMentorAI Home"
          >
            <svg
              className="w-5 h-5 text-[#0a0e14]"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342"
              />
            </svg>
          </Link>
          <div className="min-w-0">
            <h1 className="font-serif text-lg md:text-xl font-semibold tracking-tight text-surface-900 dark:text-white truncate">
              {title || "EduMentorAI"}
            </h1>
          </div>
        </div>

        {/* Center: Uppercase tracked nav links */}
        <nav
          aria-label="Quick navigation"
          className="hidden lg:flex items-center gap-7"
        >
          {CENTER_LINKS.map((link) => {
            const active =
              pathname === link.href || pathname.startsWith(link.href + "/");
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`text-[13px] font-medium uppercase tracking-[0.15em] transition-colors ${
                  active
                    ? "text-[#b8921f] dark:text-[#d4af37]"
                    : "text-surface-500 dark:text-slate-400 hover:text-surface-900 dark:hover:text-[#f9d976]"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        {/* Right: Search + ThemeToggle + 36px Avatar w/ status badge + Sign out */}
        <div className="flex items-center gap-2.5 sm:gap-3">
          <form onSubmit={handleSearch} className="hidden xl:flex items-center relative">
            <svg
              className="w-4 h-4 text-surface-400 dark:text-slate-400 absolute left-3.5 pointer-events-none"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="1.75"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M21 21l-4.35-4.35m1.35-5.65a7 7 0 11-14 0 7 7 0 0114 0z"
              />
            </svg>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search subjects…"
              aria-label="Search curriculum"
              className="w-48 pl-9 pr-4 py-2 rounded-full text-xs bg-surface-100 dark:bg-white/5 border border-surface-200 dark:border-white/[0.08] text-surface-900 dark:text-white placeholder:text-surface-400 dark:placeholder:text-slate-500 focus:outline-none focus:border-[#d4af37]/60 transition-colors"
            />
          </form>

          <ThemeToggle />

          <Link
            href="/profile"
            className="hidden sm:flex relative w-9 h-9 rounded-full gold-gradient items-center justify-center text-[#0a0e14] text-xs font-bold shadow-[0_0_14px_rgba(212,175,55,0.22)] flex-shrink-0"
            aria-label="Student profile"
            title="Profile"
          >
            {user?.name?.charAt(0)?.toUpperCase() || "?"}
            <span
              className="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-emerald-400 border-2 border-white dark:border-[#0a0e14]"
              aria-hidden="true"
            />
          </Link>

          <button
            type="button"
            onClick={() => logout()}
            className="p-2 rounded-full text-surface-500 dark:text-slate-400 hover:bg-surface-100 dark:hover:bg-white/5 hover:text-[#d4af37] transition-colors cursor-pointer"
            aria-label="Sign out"
            title="Sign out"
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="1.75"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9"
              />
            </svg>
          </button>
        </div>
      </div>
    </header>
  );
}
