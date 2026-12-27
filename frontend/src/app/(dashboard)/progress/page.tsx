"use client";

/* ============================================
   EduMentorAI — Progress Page
   ============================================ */

import Header from "@/components/dashboard/Header";
import EmptyState from "@/components/ui/EmptyState";

export default function ProgressPage() {
  return (
    <>
      <Header title="Progress" />

      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto animate-fade-in">
        <section className="mb-8">
          <h2 className="text-2xl font-bold text-surface-900 mb-1">Your Progress</h2>
          <p className="text-surface-500 text-sm">
            Track your learning journey across all subjects
          </p>
        </section>

        {/* Stats cards */}
        <section className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-8">
          {[
            { label: "Topics Completed", value: "—", icon: "📚" },
            { label: "Study Time", value: "—", icon: "⏱️" },
            { label: "Average Score", value: "—", icon: "📊" },
            { label: "Current Streak", value: "—", icon: "🔥" },
          ].map((stat) => (
            <div key={stat.label} className="rounded-2xl border border-surface-200 bg-white p-4 text-center">
              <span className="text-2xl mb-2 block">{stat.icon}</span>
              <p className="text-2xl font-bold text-surface-900">{stat.value}</p>
              <p className="text-xs text-surface-500 mt-0.5">{stat.label}</p>
            </div>
          ))}
        </section>

        {/* Concept mastery */}
        <section className="mb-8">
          <h3 className="text-lg font-semibold text-surface-900 mb-3">Concept Mastery</h3>
          <EmptyState
            title="No mastery data yet"
            message="Complete lessons and assessments to see your concept mastery levels."
          />
        </section>

        {/* Recent activity */}
        <section>
          <h3 className="text-lg font-semibold text-surface-900 mb-3">Recent Activity</h3>
          <EmptyState
            title="No activity yet"
            message="Your learning activity will appear here as you start studying."
          />
        </section>
      </div>
    </>
  );
}
