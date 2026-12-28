"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import Button from "@/components/ui/Button";
import ErrorState from "@/components/ui/ErrorState";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import { useToast } from "@/components/ui/Toast";
import { useAuth } from "@/lib/auth/context";
import * as curriculumApi from "@/lib/api/curriculum";
import { getStudentProfile, updateStudentProfile } from "@/lib/api/learner";
import type { Board, CurriculumSubject, StateBoard, StudentProfile } from "@/lib/types";

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-4 py-3 border-b border-surface-100 dark:border-white/[0.06] last:border-0">
      <dt className="text-sm font-medium text-surface-500 dark:text-slate-400 sm:w-48 flex-shrink-0">
        {label}
      </dt>
      <dd className="text-sm text-surface-900 dark:text-white">{value}</dd>
    </div>
  );
}

const CLASSES = Array.from({ length: 12 }, (_, i) => `class_${i + 1}`);

export default function ProfilePage() {
  const { user } = useAuth();
  const { addToast } = useToast();

  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [level, setLevel] = useState("class_10");
  const [board, setBoard] = useState<Board>("CBSE");
  const [boardRegion, setBoardRegion] = useState("");
  const [selectedSubjects, setSelectedSubjects] = useState<string[]>([]);
  const [strongSubjects, setStrongSubjects] = useState<string[]>([]);
  const [weakSubjects, setWeakSubjects] = useState<string[]>([]);
  const [availableSubjects, setAvailableSubjects] = useState<CurriculumSubject[]>([]);
  const [states, setStates] = useState<StateBoard[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getStudentProfile();
      setProfile(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load your profile.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    getStudentProfile()
      .then((data) => {
        if (!cancelled) {
          setProfile(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load your profile.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!editing || level === "others") {
      return;
    }
    let cancelled = false;
    if (board === "STATE_BOARD") {
      curriculumApi
        .getStates()
        .then((s) => {
          if (!cancelled) setStates(s);
        })
        .catch(() => {});
    }
    curriculumApi
      .getSubjects({
        classLevel: level,
        board,
        state: board === "STATE_BOARD" ? boardRegion || undefined : undefined,
      })
      .then((rows) => {
        if (!cancelled) setAvailableSubjects(rows);
      })
      .catch(() => {
        if (!cancelled) setAvailableSubjects([]);
      });
    return () => {
      cancelled = true;
    };
  }, [editing, level, board, boardRegion]);

  function startEditing() {
    if (!profile) return;
    setName(user?.name || "");
    setLevel(profile.education_level);
    setBoard((profile.board as Board) || "CBSE");
    setBoardRegion(profile.board_region || "");
    setSelectedSubjects(profile.subjects || []);
    setStrongSubjects(profile.strong_subjects || []);
    setWeakSubjects(profile.weak_subjects || []);
    setEditing(true);
  }

  function toggleSubject(code: string) {
    setSelectedSubjects((prev) => {
      if (prev.includes(code)) {
        setStrongSubjects((s) => s.filter((x) => x !== code));
        setWeakSubjects((w) => w.filter((x) => x !== code));
        return prev.filter((x) => x !== code);
      }
      return [...prev, code];
    });
  }

  function toggleStrength(code: string, target: "strong" | "weak") {
    if (target === "strong") {
      setWeakSubjects((w) => w.filter((x) => x !== code));
      setStrongSubjects((s) =>
        s.includes(code) ? s.filter((x) => x !== code) : [...s, code]
      );
    } else {
      setStrongSubjects((s) => s.filter((x) => x !== code));
      setWeakSubjects((w) =>
        w.includes(code) ? w.filter((x) => x !== code) : [...w, code]
      );
    }
  }

  async function handleSave() {
    if (!name.trim()) {
      addToast("error", "Name cannot be empty.");
      return;
    }
    if (level !== "others" && board === "STATE_BOARD" && !boardRegion) {
      addToast("error", "Please select a state for State Board.");
      return;
    }
    setSaving(true);
    try {
      const updated = await updateStudentProfile({
        name: name.trim(),
        education_level: level,
        board: level === "others" ? null : board,
        board_region: level !== "others" && board === "STATE_BOARD" ? boardRegion : null,
        subjects: level === "others" ? [] : selectedSubjects,
        strong_subjects: level === "others" ? [] : strongSubjects,
        weak_subjects: level === "others" ? [] : weakSubjects,
      });
      setProfile(updated);
      setEditing(false);
      addToast("success", "Profile updated.");
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Could not save profile changes.");
    } finally {
      setSaving(false);
    }
  }

  const subjectName = (code: string) =>
    profile?.subject_details.find((s) => s.code === code)?.name || code;

  return (
    <>
      <Header title="Profile" />
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-4xl mx-auto space-y-6 stagger-in">
        <div className="rounded-[2.5rem] glass-luxury gold-mesh-hero p-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-2xl gold-gradient flex items-center justify-center text-[#0a0e14] text-2xl font-bold shadow-[0_0_20px_rgba(212,175,55,0.22)]">
              {(editing ? name : user?.name)?.charAt(0)?.toUpperCase() || "?"}
            </div>
            <div>
              <h2 className="font-serif text-2xl font-semibold text-surface-900 dark:text-white">
                {user?.name || "Student"}
              </h2>
              <p className="text-sm text-surface-500 dark:text-slate-400">
                {user?.email || ""}
              </p>
            </div>
          </div>
          {profile && !editing && (
            <Button
              variant="primary"
              size="sm"
              onClick={startEditing}
              className="gold-gradient !text-[#0a0e14] !border-0 font-semibold rounded-full px-5"
            >
              Edit Profile
            </Button>
          )}
        </div>

        <section className="rounded-3xl glass-luxury p-6 space-y-4">
          <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
            Academic Profile
          </h3>
          {loading ? (
            <LoadingSpinner size="md" label="Loading profile…" className="py-8" />
          ) : error ? (
            <div className="space-y-4">
              <ErrorState title="Could not load profile" message={error} onRetry={load} />
              <div className="text-center">
                <Link
                  href="/onboarding"
                  className="text-sm font-semibold text-[#b8921f] dark:text-[#d4af37] hover:underline"
                >
                  Complete Onboarding →
                </Link>
              </div>
            </div>
          ) : editing ? (
            <div className="space-y-5">
              <Input
                id="profile-name"
                label="Full Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="profile-level" className="block text-xs font-semibold text-surface-600 dark:text-slate-300 mb-1">
                    Class / Level
                  </label>
                  <select
                    id="profile-level"
                    value={level}
                    onChange={(e) => setLevel(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
                  >
                    {CLASSES.map((c) => (
                      <option key={c} value={c}>
                        {c.replace("class_", "Class ")}
                      </option>
                    ))}
                    <option value="others">Others (Independent learner)</option>
                  </select>
                </div>

                {level !== "others" && (
                  <div>
                    <label htmlFor="profile-board" className="block text-xs font-semibold text-surface-600 dark:text-slate-300 mb-1">
                      Board
                    </label>
                    <select
                      id="profile-board"
                      value={board}
                      onChange={(e) => setBoard(e.target.value as Board)}
                      className="w-full px-3.5 py-2.5 rounded-xl border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
                    >
                      <option value="CBSE">CBSE</option>
                      <option value="ICSE">ICSE</option>
                      <option value="STATE_BOARD">State Board</option>
                    </select>
                  </div>
                )}
              </div>

              {level !== "others" && board === "STATE_BOARD" && (
                <div>
                  <label htmlFor="profile-state" className="block text-xs font-semibold text-surface-600 dark:text-slate-300 mb-1">
                    State
                  </label>
                  <select
                    id="profile-state"
                    value={boardRegion}
                    onChange={(e) => setBoardRegion(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-surface-300 dark:border-white/10 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
                  >
                    <option value="">Select state…</option>
                    {states.map((s) => (
                      <option key={s.code} value={s.code}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {level !== "others" && availableSubjects.length > 0 && (
                <div className="space-y-3">
                  <p className="text-xs font-semibold text-surface-600 dark:text-slate-300">
                    Enrolled Subjects (click to toggle)
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {availableSubjects.map((sub) => {
                      const active = selectedSubjects.includes(sub.code);
                      return (
                        <button
                          key={sub.code}
                          type="button"
                          onClick={() => toggleSubject(sub.code)}
                          className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border cursor-pointer ${
                            active
                              ? "gold-gradient text-[#0a0e14] border-transparent"
                              : "border-surface-300 dark:border-white/10 text-surface-700 dark:text-slate-300"
                          }`}
                        >
                          {sub.name}
                        </button>
                      );
                    })}
                  </div>

                  {selectedSubjects.length > 0 && (
                    <div className="space-y-2 pt-2 border-t border-surface-200 dark:border-white/[0.08]">
                      <p className="text-xs font-semibold text-surface-600 dark:text-slate-300">
                        Mark Strong or Needs Focus
                      </p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {selectedSubjects.map((code) => {
                          const label =
                            availableSubjects.find((s) => s.code === code)?.name || subjectName(code);
                          const isStrong = strongSubjects.includes(code);
                          const isWeak = weakSubjects.includes(code);
                          return (
                            <div
                              key={code}
                              className="flex items-center justify-between gap-2 p-2.5 rounded-xl border border-surface-200 dark:border-white/10 text-xs"
                            >
                              <span className="truncate font-medium text-surface-900 dark:text-white">
                                {label}
                              </span>
                              <div className="flex gap-1.5 flex-shrink-0">
                                <button
                                  type="button"
                                  onClick={() => toggleStrength(code, "strong")}
                                  className={`px-2 py-0.5 rounded-lg border cursor-pointer ${
                                    isStrong
                                      ? "bg-emerald-500/20 border-emerald-400 text-emerald-700 dark:text-emerald-300"
                                      : "border-surface-300 dark:border-white/10 text-surface-500"
                                  }`}
                                >
                                  Strong
                                </button>
                                <button
                                  type="button"
                                  onClick={() => toggleStrength(code, "weak")}
                                  className={`px-2 py-0.5 rounded-lg border cursor-pointer ${
                                    isWeak
                                      ? "bg-amber-500/20 border-amber-400 text-amber-800 dark:text-[#f9d976]"
                                      : "border-surface-300 dark:border-white/10 text-surface-500"
                                  }`}
                                >
                                  Focus
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}

              <div className="flex justify-end gap-2.5 pt-3 border-t border-surface-200 dark:border-white/[0.08]">
                <Button variant="ghost" onClick={() => setEditing(false)}>
                  Cancel
                </Button>
                <Button
                  variant="primary"
                  isLoading={saving}
                  onClick={() => void handleSave()}
                  className="shimmer-btn !text-[#0a0e14] !border-0 font-semibold rounded-full px-6"
                >
                  Save Changes
                </Button>
              </div>
            </div>
          ) : profile ? (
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
              {profile.board_region && <InfoRow label="State" value={profile.board_region} />}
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
                label="Preferred Language"
                value={
                  profile.preferred_language === "hi"
                    ? "Hindi"
                    : profile.preferred_language === "hinglish"
                    ? "Hinglish"
                    : "English"
                }
              />
            </dl>
          ) : null}
        </section>
      </div>
    </>
  );
}
