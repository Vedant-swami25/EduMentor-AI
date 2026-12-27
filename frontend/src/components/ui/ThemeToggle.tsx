"use client";

/* ============================================
   EduMentorAI — Theme Toggle (Light / Dark / System)
   ============================================ */

import { useTheme, type Theme } from "@/lib/auth/ThemeProvider";

const THEME_ORDER: Theme[] = ["system", "light", "dark"];

const THEME_META: Record<Theme, { label: string }> = {
  light: { label: "Light" },
  dark: { label: "Dark" },
  system: { label: "System" },
};

export default function ThemeToggle() {
  const { theme, resolvedTheme, setTheme } = useTheme();

  function cycleTheme() {
    const idx = THEME_ORDER.indexOf(theme);
    const next = THEME_ORDER[(idx + 1) % THEME_ORDER.length];
    setTheme(next);
  }

  return (
    <button
      type="button"
      onClick={cycleTheme}
      title={`Theme: ${THEME_META[theme].label} (${resolvedTheme}) — click to switch`}
      aria-label={`Current theme: ${THEME_META[theme].label}. Click to switch theme.`}
      className="inline-flex items-center gap-1.5 px-2.5 py-2 rounded-xl text-surface-600 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-800 transition-colors text-xs font-medium cursor-pointer"
    >
      {theme === "system" ? (
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.75">
          <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
        </svg>
      ) : resolvedTheme === "dark" ? (
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.75">
          <path strokeLinecap="round" strokeLinejoin="round" d="M21.752 15.002A9.718 9.718 0 0118 15.75c-5.385 0-9.75-4.365-9.75-9.75 0-1.33.266-2.597.748-3.752A9.753 9.753 0 003 11.25C3 16.635 7.365 21 12.75 21a9.753 9.753 0 009.002-5.998z" />
        </svg>
      ) : (
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.75">
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v2.25m6.364.386l-1.591 1.591M21 12h-2.25m-.386 6.364l-1.591-1.591M12 18.75V21m-4.773-4.227l-1.591 1.591M5.25 12H3m4.227-4.227L5.636 5.636M15.75 12a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0z" />
        </svg>
      )}
      <span className="hidden sm:inline">{THEME_META[theme].label}</span>
    </button>
  );
}
