"use client";

/* ============================================
   EduMentorAI — Reusable Phase 1 Placeholder Card
   Used by Documents, Teaching Room, Topic Mastery,
   Assessment, and Learning Roadmap.
   ============================================ */

import Link from "next/link";
import type { ReactNode } from "react";
import Header from "@/components/dashboard/Header";

interface PhasePlaceholderProps {
  title: string;
  phaseLabel: string;
  heading: string;
  description: string;
  plannedCapabilities: string[];
  icon: ReactNode;
}

export default function PhasePlaceholder({
  title,
  phaseLabel,
  heading,
  description,
  plannedCapabilities,
  icon,
}: PhasePlaceholderProps) {
  return (
    <>
      <Header title={title} />
      <div className="px-4 md:px-6 py-8 md:py-12 max-w-4xl mx-auto animate-fade-in">
        <div className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-10 shadow-sm">
          <div className="flex flex-col sm:flex-row sm:items-start gap-5 mb-6">
            <div className="w-14 h-14 rounded-2xl gradient-primary flex items-center justify-center text-white flex-shrink-0 shadow-sm">
              {icon}
            </div>
            <div>
              <span className="inline-block px-3 py-1 rounded-full text-xs font-semibold bg-primary-50 dark:bg-primary-950 text-primary-700 dark:text-primary-300 border border-primary-200 dark:border-primary-800 mb-3">
                UI Foundation · {phaseLabel}
              </span>
              <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                {heading}
              </h2>
              <p className="text-sm md:text-base text-surface-600 dark:text-surface-400 leading-relaxed">
                {description}
              </p>
            </div>
          </div>

          <div className="rounded-2xl bg-surface-50 dark:bg-surface-950 border border-surface-200 dark:border-surface-800 p-5 mb-6">
            <h3 className="text-sm font-semibold text-surface-800 dark:text-surface-200 mb-3">
              Planned Capabilities
            </h3>
            <ul className="space-y-2">
              {plannedCapabilities.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2.5 text-sm text-surface-600 dark:text-surface-400"
                >
                  <span className="w-1.5 h-1.5 rounded-full bg-primary-500 mt-2 flex-shrink-0" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/learn"
              className="px-5 py-2.5 rounded-xl text-sm font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors"
            >
              Browse Curriculum in Learn
            </Link>
            <Link
              href="/dashboard"
              className="px-5 py-2.5 rounded-xl text-sm font-semibold border border-surface-300 dark:border-surface-700 text-surface-700 dark:text-surface-200 hover:bg-surface-100 dark:hover:bg-surface-800 transition-colors"
            >
              Back to Dashboard
            </Link>
          </div>
        </div>
      </div>
    </>
  );
}
