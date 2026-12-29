"use client";

/* ============================================
   Edumentor AI — Simple 3-Step Study Roadmap
   Step 1: Choose Class & Subject (from saved profile) OR Specific Topic
   Step 2: Choose Number of Days & Daily Study Hours
   Step 3: Generate clean Day-wise Study Schedule ONLY
   Zero clutter, zero redundant dashboards or technical info.
   ============================================ */

import { useEffect, useState } from "react";
import Link from "next/link";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import {
  generateStudyPlan,
  type GeneratedStudyPlan,
} from "@/lib/api/intelligence";
import { getStudentProfile } from "@/lib/api/learner";

const DAY_TYPE_BADGE: Record<string, { label: string; cls: string }> = {
  learn: {
    label: "Learn",
    cls: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  },
  practice: {
    label: "Practice",
    cls: "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300",
  },
  revision: {
    label: "Revision",
    cls: "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300",
  },
  assessment: {
    label: "Assessment Prep",
    cls: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  },
};

const STORAGE_KEY = "edumentor_simple_roadmap_v1";

function formatMinutes(mins: number): string {
  const m = Math.max(15, Math.round(mins));
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  const rem = m % 60;
  return rem === 0 ? `${h} hr` : `${h} hr ${rem} min`;
}

export default function StudyPlanBuilder() {
  const { addToast } = useToast();
  const [mode, setMode] = useState<"class_subject" | "topic">("class_subject");
  const [subject, setSubject] = useState("");
  const [topic, setTopic] = useState("");
  const [targetDays, setTargetDays] = useState(7);
  const [hoursPerDay, setHoursPerDay] = useState(1);

  const [profileLabel, setProfileLabel] = useState("");
  const [profileSubjects, setProfileSubjects] = useState<string[]>([]);

  const [generating, setGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [plan, setPlan] = useState<GeneratedStudyPlan | null>(null);
  const [completedDays, setCompletedDays] = useState<Record<number, boolean>>({});

  useEffect(() => {
    let cancelled = false;
    getStudentProfile()
      .then((prof) => {
        if (cancelled || !prof) return;
        const lvl =
          prof.education_level === "others"
            ? "Higher Education"
            : prof.education_level.replace("class_", "Class ");
        const brd =
          prof.board && prof.board !== "OTHER"
            ? prof.board === "STATE_BOARD"
              ? "State Board"
              : prof.board
            : "";
        setProfileLabel(brd ? `${lvl} · ${brd}` : lvl);
        const names = (prof.subject_details || []).map((s) => s.name).filter(Boolean);
        setProfileSubjects(names);
        if (names.length > 0) setSubject((prev) => prev || names[0]);
      })
      .catch(() => {});

    Promise.resolve().then(() => {
      if (cancelled) return;
      try {
        const raw = window.localStorage.getItem(STORAGE_KEY);
        if (!raw) return;
        const saved = JSON.parse(raw) as {
          plan?: GeneratedStudyPlan;
          completedDays?: Record<number, boolean>;
        };
        if (saved.plan?.days?.length) {
          setPlan(saved.plan);
          setCompletedDays(saved.completedDays || {});
        }
      } catch {
        // ignore storage errors
      }
    });

    return () => {
      cancelled = true;
    };
  }, []);

  function persistState(nextPlan: GeneratedStudyPlan, nextDone: Record<number, boolean>) {
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ plan: nextPlan, completedDays: nextDone })
      );
    } catch {
      // ignore storage errors
    }
  }

  async function handleGenerate() {
    setErrorMsg(null);
    if (mode === "class_subject" && !subject.trim()) {
      setErrorMsg("Please choose or enter a subject.");
      return;
    }
    if (mode === "topic" && !topic.trim()) {
      setErrorMsg("Please enter the topic you want to study.");
      return;
    }
    const cleanDays = Math.max(1, Math.min(90, Math.round(targetDays || 1)));
    const cleanHours = Math.max(0.5, Math.min(12, Number(hoursPerDay || 1)));

    setGenerating(true);
    try {
      const res = await generateStudyPlan({
        mode,
        subject: mode === "class_subject" ? subject.trim() : undefined,
        topic: mode === "topic" ? topic.trim() : undefined,
        target_days: cleanDays,
        hours_per_day: cleanHours,
      });
      setPlan(res);
      setCompletedDays({});
      persistState(res, {});
      addToast("success", `Your ${res.selected_days}-day study roadmap is ready.`);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not generate your roadmap. Please try again."
      );
    } finally {
      setGenerating(false);
    }
  }

  function toggleDay(dayNum: number) {
    if (!plan) return;
    setCompletedDays((prev) => {
      const next = { ...prev, [dayNum]: !prev[dayNum] };
      persistState(plan, next);
      return next;
    });
  }

  function handleReset() {
    setPlan(null);
    setCompletedDays({});
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
  }

  // If a roadmap is generated, show ONLY the clean day-wise study schedule!
  if (plan) {
    const nextPendingDay = plan.days.find((d) => !completedDays[d.day]);
    return (
      <section className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-surface-200 dark:border-white/[0.08] pb-4">
          <div>
            <h2 className="font-serif text-2xl md:text-3xl font-semibold text-surface-900 dark:text-white">
              {plan.title}
            </h2>
            <p className="text-sm text-surface-600 dark:text-slate-300 mt-1">
              {plan.selected_days} day{plan.selected_days === 1 ? "" : "s"} ·{" "}
              {formatMinutes((plan.selected_hours_per_day ?? (plan.days[0]?.estimated_minutes || 60) / 60) * 60)} / day
              {plan.recommended_days !== plan.selected_days
                ? ` (recommended: ${plan.recommended_days} days)`
                : ""}
            </p>
            {plan.summary && (
              <p className="text-xs text-surface-500 dark:text-slate-400 mt-1">
                {plan.summary}
              </p>
            )}
          </div>
          <Button variant="outline" size="sm" onClick={handleReset}>
            New Roadmap
          </Button>
        </div>

        <ol className="space-y-3">
          {plan.days.map((d) => {
            const done = Boolean(completedDays[d.day]);
            const isNext = !done && nextPendingDay?.day === d.day;
            const badge = DAY_TYPE_BADGE[d.type] || DAY_TYPE_BADGE.learn;
            return (
              <li
                key={d.day}
                className={`rounded-2xl border p-5 transition-all ${
                  done
                    ? "border-emerald-500/40 bg-emerald-500/[0.04]"
                    : isNext
                    ? "border-[#d4af37] bg-[#d4af37]/[0.06]"
                    : "border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.02]"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3 min-w-0">
                    <button
                      type="button"
                      onClick={() => toggleDay(d.day)}
                      aria-label={done ? `Mark Day ${d.day} incomplete` : `Mark Day ${d.day} complete`}
                      className={`mt-0.5 w-6 h-6 rounded-full border-2 flex items-center justify-center text-xs font-bold flex-shrink-0 cursor-pointer transition-colors ${
                        done
                          ? "bg-emerald-500 border-emerald-500 text-white"
                          : "border-surface-300 dark:border-white/25 text-transparent hover:border-[#d4af37]"
                      }`}
                    >
                      ✓
                    </button>
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-bold uppercase tracking-wider text-[#b8921f] dark:text-[#d4af37]">
                          Day {d.day}
                          {isNext ? " · Study Today" : ""}
                        </span>
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${badge.cls}`}>
                          {badge.label}
                        </span>
                        <span className="text-xs text-surface-500 dark:text-slate-400">
                          {formatMinutes(d.estimated_minutes)}
                        </span>
                      </div>
                      <h3 className={`text-base font-bold ${done ? "line-through text-surface-500 dark:text-slate-400" : "text-surface-900 dark:text-white"}`}>
                        {d.topic}
                      </h3>
                      <p className="text-sm text-surface-700 dark:text-slate-300">{d.goal}</p>
                      {(d.subtopics?.length ?? 0) > 0 && (
                        <p className="text-xs text-surface-500 dark:text-slate-400">
                          Topics: {(d.subtopics || []).join(" · ")}
                        </p>
                      )}
                      {d.tasks?.length > 0 && (
                        <ul className="list-disc pl-4 text-xs text-surface-600 dark:text-slate-300 space-y-0.5 pt-1">
                          {d.tasks.map((task, idx) => (
                            <li key={idx}>{task}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                  <Link
                    href={`/teaching-room?topic=${encodeURIComponent(d.topic || plan.target)}`}
                    className="px-4 py-2 rounded-full text-xs font-semibold gold-gradient text-[#0a0e14] whitespace-nowrap hover:opacity-95 transition-opacity"
                  >
                    {done ? "Review" : "Start Lesson"}
                  </Link>
                </div>
              </li>
            );
          })}
        </ol>
      </section>
    );
  }

  // Clean 3-Step Setup Form
  return (
    <section className="rounded-3xl glass-luxury p-6 md:p-8 space-y-7 max-w-3xl mx-auto">
      <div className="space-y-1">
        <h2 className="font-serif text-2xl md:text-3xl font-semibold text-surface-900 dark:text-white">
          Create Your Study Roadmap
        </h2>
        <p className="text-sm text-surface-600 dark:text-slate-300">
          Choose what to study and how much time you have. We&apos;ll organize a realistic day-wise schedule for you.
        </p>
      </div>

      {/* Step 1: Choose What to Study */}
      <div className="space-y-3">
        <p className="text-xs font-bold uppercase tracking-[0.15em] text-[#b8921f] dark:text-[#d4af37]">
          Step 1 · Choose What to Study
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setMode("class_subject")}
            className={`p-4 rounded-2xl border-2 text-left transition-all cursor-pointer ${
              mode === "class_subject"
                ? "border-[#d4af37] bg-[#d4af37]/10"
                : "border-surface-200 dark:border-white/10 hover:border-[#d4af37]/50"
            }`}
          >
            <p className="font-semibold text-surface-900 dark:text-white">
              Class &amp; Subject
            </p>
            <p className="text-xs text-surface-500 dark:text-slate-400 mt-0.5">
              {profileLabel ? `Uses ${profileLabel}` : "Uses your saved profile"}
            </p>
          </button>

          <button
            type="button"
            onClick={() => setMode("topic")}
            className={`p-4 rounded-2xl border-2 text-left transition-all cursor-pointer ${
              mode === "topic"
                ? "border-[#d4af37] bg-[#d4af37]/10"
                : "border-surface-200 dark:border-white/10 hover:border-[#d4af37]/50"
            }`}
          >
            <p className="font-semibold text-surface-900 dark:text-white">
              Specific Topic
            </p>
            <p className="text-xs text-surface-500 dark:text-slate-400 mt-0.5">
              Focus on one chapter or concept
            </p>
          </button>
        </div>

        {mode === "class_subject" ? (
          <div className="space-y-2 pt-1">
            {profileSubjects.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {profileSubjects.map((name) => (
                  <button
                    key={name}
                    type="button"
                    onClick={() => setSubject(name)}
                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border cursor-pointer transition-colors ${
                      subject === name
                        ? "gold-gradient text-[#0a0e14] border-transparent"
                        : "border-surface-300 dark:border-white/15 text-surface-700 dark:text-slate-300 hover:border-[#d4af37]"
                    }`}
                  >
                    {name}
                  </button>
                ))}
              </div>
            ) : null}
            <Input
              id="rm-subject"
              label="Subject"
              placeholder="e.g., Mathematics, Science, Physics…"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
          </div>
        ) : (
          <Input
            id="rm-topic"
            label="Topic"
            placeholder="e.g., Probability, Photosynthesis, Quadratic Equations…"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
          />
        )}
      </div>

      {/* Step 2: Choose Study Duration */}
      <div className="space-y-3">
        <p className="text-xs font-bold uppercase tracking-[0.15em] text-[#b8921f] dark:text-[#d4af37]">
          Step 2 · Choose Study Duration
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="rm-days" className="block text-sm font-medium text-surface-700 dark:text-slate-200 mb-1.5">
              Number of days
            </label>
            <input
              id="rm-days"
              type="number"
              min={1}
              max={90}
              value={targetDays}
              onChange={(e) => setTargetDays(Number(e.target.value))}
              className="w-full px-4 py-2.5 rounded-xl border border-surface-300 dark:border-white/15 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
            />
          </div>
          <div>
            <label htmlFor="rm-hours" className="block text-sm font-medium text-surface-700 dark:text-slate-200 mb-1.5">
              Daily study hours
            </label>
            <input
              id="rm-hours"
              type="number"
              min={0.5}
              max={12}
              step={0.5}
              value={hoursPerDay}
              onChange={(e) => setHoursPerDay(Number(e.target.value))}
              className="w-full px-4 py-2.5 rounded-xl border border-surface-300 dark:border-white/15 bg-white dark:bg-[#0f1520] text-sm text-surface-900 dark:text-white"
            />
          </div>
        </div>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="p-3.5 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400"
        >
          {errorMsg}
        </div>
      )}

      {/* Step 3: Generate Roadmap */}
      <div className="pt-1">
        <Button
          variant="primary"
          size="lg"
          isLoading={generating}
          onClick={() => void handleGenerate()}
          className="shimmer-btn !text-[#0a0e14] font-semibold !border-0 rounded-full px-8"
        >
          Generate Roadmap
        </Button>
      </div>
    </section>
  );
}
