"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import ErrorState from "@/components/ui/ErrorState";
import { useAuth } from "@/lib/auth/context";
import { getStudentProfile } from "@/lib/api/learner";
import type { StudentProfile } from "@/lib/types";

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-4 py-3 border-b border-surface-100 dark:border-surface-800 last:border-0">
      <dt className="text-sm font-medium text-surface-500 dark:text-surface-400 sm:w-48 flex-shrink-0">
        {label}
      </dt>
      <dd className="text-sm text-surface-900 dark:text-white">{value}</dd>
    </div>
  );
}

export default function ProfilePage() {
  const { user } = useAuth();
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getStudentProfile();
      setProfile(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load profile");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    getStudentProfile()
      .then((data) => {
        if (!cancelled) setProfile(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load profile");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const subjectName = (code: string) =>
    profile?.subject_details.find((s) => s.code === code)?.name || code;

  return (
    <>
      <Header title="Profile" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-3xl mx-auto animate-fade-in space-y-6">
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl gradient-primary flex items-center justify-center text-white text-2xl font-bold">
            {user?.name?.charAt(0)?.toUpperCase() || "?"}
          </div>
          <div>
            <h2 className="text-xl font-bold text-surface-900 dark:text-white">
              {user?.name || "Student"}
            </h2>
            <p className="text-sm text-surface-500 dark:text-surface-400">
              {user?.email || ""}
            </p>
          </div>
        </div>

        <section>
          <h3 className="text-lg font-semibold text-surface-900 dark:text-white mb-4">
            Student Profile
          </h3>
          {loading ? (
            <LoadingSpinner size="md" label="Loading profile…" className="py-8" />
          ) : error ? (
            <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 space-y-4">
              <ErrorState title="Could not load profile" message={error} onRetry={load} />
              <div className="text-center">
                <Link
                  href="/onboarding"
                  className="text-sm font-semibold text-primary-600 dark:text-primary-400 hover:underline"
                >
                  Complete Onboarding →
                </Link>
              </div>
            </div>
          ) : profile ? (
            <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6">
              <dl>
                <InfoRow
                  label="Class / Level"
                  value={
                    profile.education_level === "others"
                      ? "Others"
                      : profile.education_level.replace("class_", "Class ")
                  }
                />
                <InfoRow
                  label="Board"
                  value={
                    profile.education_level === "others"
                      ? "Not applicable (Independent learner)"
                      : profile.board === "STATE_BOARD"
                      ? "State Board"
                      : profile.board || "—"
                  }
                />
                {profile.board_region && (
                  <InfoRow label="State" value={profile.board_region} />
                )}
                <InfoRow
                  label="Subjects"
                  value={
                    profile.subjects.length > 0
                      ? profile.subjects.map(subjectName).join(", ")
                      : "None"
                  }
                />
                <InfoRow
                  label="Strong Subjects"
                  value={
                    profile.strong_subjects.length > 0
                      ? profile.strong_subjects.map(subjectName).join(", ")
                      : "None"
                  }
                />
                <InfoRow
                  label="Weak Subjects"
                  value={
                    profile.weak_subjects.length > 0
                      ? profile.weak_subjects.map(subjectName).join(", ")
                      : "None"
                  }
                />
                <InfoRow
                  label="Theme Preference"
                  value={
                    profile.theme_preference.charAt(0).toUpperCase() +
                    profile.theme_preference.slice(1)
                  }
                />
              </dl>
            </div>
          ) : null}
        </section>
      </div>
    </>
  );
}
