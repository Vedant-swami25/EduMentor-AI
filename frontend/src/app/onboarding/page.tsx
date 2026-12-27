"use client";

/* ============================================
   EduMentorAI — Phase 1 Onboarding Flow
   Class 1–12: Class -> Board (& State) -> Subjects -> Strong & Weak Subjects
   Others: Class ("Others") -> Done! (No board, state, subjects, strong, weak)
   ============================================ */

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth/context";
import { useToast } from "@/components/ui/Toast";
import { useTheme } from "@/lib/auth/ThemeProvider";
import { useOnboarding, validateStep } from "@/lib/hooks/useOnboarding";
import { OnboardingStep } from "@/lib/types/onboarding";
import { createStudentProfile } from "@/lib/api/learner";
import { getStates, getSubjects } from "@/lib/api/curriculum";
import { ApiRequestError } from "@/lib/api/client";
import type { Board, EducationLevel, StateBoard } from "@/lib/types";
import ProgressBar from "@/components/onboarding/ProgressBar";
import SelectableCard from "@/components/ui/SelectableCard";
import SearchableSelect from "@/components/ui/SearchableSelect";
import Button from "@/components/ui/Button";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import ErrorState from "@/components/ui/ErrorState";
import ThemeToggle from "@/components/ui/ThemeToggle";

const EDUCATION_LEVELS: { value: EducationLevel; label: string }[] = [
  ...Array.from({ length: 12 }, (_, idx) => ({
    value: `class_${idx + 1}` as EducationLevel,
    label: `Class ${idx + 1}`,
  })),
  { value: "others", label: "Others" },
];

const BOARDS: { value: Board; label: string; description: string }[] = [
  { value: "CBSE", label: "CBSE", description: "Central Board of Secondary Education" },
  { value: "ICSE", label: "ICSE", description: "Indian Certificate of Secondary Education" },
  { value: "STATE_BOARD", label: "State Board", description: "State-level education board" },
];

export default function OnboardingPage() {
  const router = useRouter();
  const { isLoading: authLoading, isAuthenticated } = useAuth();
  const { theme } = useTheme();
  const { addToast } = useToast();
  const {
    state,
    updateData,
    goNext,
    goBack,
    setIsSubmitting,
    setSubmitError,
    clearSession,
  } = useOnboarding();

  const [validationErrors, setValidationErrors] = useState<string[]>([]);
  const [states, setStates] = useState<StateBoard[]>([]);
  const [statesLoading, setStatesLoading] = useState(false);
  const [statesError, setStatesError] = useState<string | null>(null);
  const [subjectsLoading, setSubjectsLoading] = useState(false);
  const [subjectsError, setSubjectsError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push("/login?redirect=/onboarding");
    }
  }, [authLoading, isAuthenticated, router]);

  // Load states when STATE_BOARD selected
  const fetchStates = useCallback(async () => {
    setStatesLoading(true);
    setStatesError(null);
    try {
      const list = await getStates();
      setStates(list);
    } catch (err) {
      setStatesError(err instanceof Error ? err.message : "Failed to load states");
    } finally {
      setStatesLoading(false);
    }
  }, []);

  useEffect(() => {
    if (state.data.board !== "STATE_BOARD" || states.length > 0) return;
    let cancelled = false;
    getStates()
      .then((list) => {
        if (!cancelled) setStates(list);
      })
      .catch((err) => {
        if (!cancelled) {
          setStatesError(err instanceof Error ? err.message : "Failed to load states");
        }
      })
      .finally(() => {
        if (!cancelled) setStatesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [state.data.board, states.length]);

  // Dynamically load subjects when on Step 3
  const fetchSubjects = useCallback(async () => {
    if (!state.data.educationLevel || state.data.educationLevel === "others" || !state.data.board) {
      return;
    }
    setSubjectsLoading(true);
    setSubjectsError(null);
    try {
      const list = await getSubjects({
        classLevel: state.data.educationLevel,
        board: state.data.board,
        state: state.data.boardRegion,
      });
      updateData({
        subjectDetails: list,
        subjects: list.map((s) => s.code),
        strongSubjects: state.data.strongSubjects.filter((c) =>
          list.some((s) => s.code === c)
        ),
        weakSubjects: state.data.weakSubjects.filter((c) =>
          list.some((s) => s.code === c)
        ),
      });
    } catch (err) {
      setSubjectsError(err instanceof Error ? err.message : "Failed to load subjects");
    } finally {
      setSubjectsLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.data.educationLevel, state.data.board, state.data.boardRegion]);

  useEffect(() => {
    if (state.currentStep !== OnboardingStep.SUBJECT_SELECTION) return;
    if (!state.data.educationLevel || state.data.educationLevel === "others" || !state.data.board) {
      return;
    }
    let cancelled = false;
    getSubjects({
      classLevel: state.data.educationLevel,
      board: state.data.board,
      state: state.data.boardRegion,
    })
      .then((list) => {
        if (cancelled) return;
        updateData({
          subjectDetails: list,
          subjects: list.map((s) => s.code),
          strongSubjects: state.data.strongSubjects.filter((c) =>
            list.some((s) => s.code === c)
          ),
          weakSubjects: state.data.weakSubjects.filter((c) =>
            list.some((s) => s.code === c)
          ),
        });
      })
      .catch((err) => {
        if (!cancelled) {
          setSubjectsError(err instanceof Error ? err.message : "Failed to load subjects");
        }
      })
      .finally(() => {
        if (!cancelled) setSubjectsLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.currentStep, state.data.educationLevel, state.data.board, state.data.boardRegion]);

  const handleNext = () => {
    const result = validateStep(state.currentStep, state.data);
    if (!result.isValid) {
      setValidationErrors(result.errors);
      return;
    }
    setValidationErrors([]);
    goNext();
  };

  const handleSubmit = async () => {
    const result = validateStep(state.currentStep, state.data);
    if (!result.isValid) {
      setValidationErrors(result.errors);
      return;
    }
    setValidationErrors([]);
    setIsSubmitting(true);
    setSubmitError(null);

    try {
      const isOthers = state.data.educationLevel === "others";
      await createStudentProfile(
        isOthers
          ? {
              education_level: "others",
              theme_preference: theme,
            }
          : {
              education_level: state.data.educationLevel!,
              board: state.data.board!,
              board_region:
                state.data.board === "STATE_BOARD" ? state.data.boardRegion : null,
              subjects: state.data.subjects,
              strong_subjects: state.data.strongSubjects,
              weak_subjects: state.data.weakSubjects,
              theme_preference: theme,
            }
      );
      clearSession();
      addToast("success", "Profile setup complete!");
      router.push("/dashboard");
    } catch (err) {
      const msg =
        err instanceof ApiRequestError
          ? err.message
          : "Failed to save your onboarding profile.";
      setSubmitError(msg);
      addToast("error", msg);
    } finally {
      setIsSubmitting(false);
    }
  };

  const toggleStrong = (code: string) => {
    const nextStrong = new Set(state.data.strongSubjects);
    const nextWeak = new Set(state.data.weakSubjects);
    if (nextStrong.has(code)) {
      nextStrong.delete(code);
    } else {
      nextStrong.add(code);
      nextWeak.delete(code);
    }
    updateData({
      strongSubjects: Array.from(nextStrong),
      weakSubjects: Array.from(nextWeak),
    });
  };

  const toggleWeak = (code: string) => {
    const nextStrong = new Set(state.data.strongSubjects);
    const nextWeak = new Set(state.data.weakSubjects);
    if (nextWeak.has(code)) {
      nextWeak.delete(code);
    } else {
      nextWeak.add(code);
      nextStrong.delete(code);
    }
    updateData({
      strongSubjects: Array.from(nextStrong),
      weakSubjects: Array.from(nextWeak),
    });
  };

  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface-50 dark:bg-surface-950">
        <LoadingSpinner size="lg" label="Loading…" />
      </div>
    );
  }
  if (!isAuthenticated) return null;

  const isLastStep = state.currentStepIndex === state.totalSteps - 1;
  const isOthers = state.data.educationLevel === "others";

  return (
    <div className="min-h-screen bg-surface-50 dark:bg-surface-950 flex flex-col">
      <header className="border-b border-surface-200 dark:border-surface-800 bg-white/85 dark:bg-surface-900/85 backdrop-blur-sm sticky top-0 z-20">
        <div className="max-w-2xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg gradient-primary flex items-center justify-center">
              <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342" />
              </svg>
            </div>
            <span className="text-lg font-bold text-surface-900 dark:text-white">
              EduMentor<span className="text-primary-600 dark:text-primary-400">AI</span>
            </span>
          </div>
          <ThemeToggle />
        </div>
      </header>

      <main className="flex-1 flex flex-col max-w-2xl mx-auto w-full px-4 py-8">
        <div className="mb-8">
          <ProgressBar currentStep={state.currentStepIndex} totalSteps={state.totalSteps} />
        </div>

        <div className="flex-1">
          {/* Step 1: Class Selection */}
          {state.currentStep === OnboardingStep.CLASS_SELECTION && (
            <div className="animate-fade-in">
              <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                Which class are you studying in?
              </h2>
              <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                Select Class 1–12 for board curriculum setup, or Others for independent learning.
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3" role="listbox" aria-label="Select your class">
                {EDUCATION_LEVELS.map((lvl) => (
                  <SelectableCard
                    key={lvl.value}
                    value={lvl.value}
                    label={lvl.label}
                    selected={state.data.educationLevel === lvl.value}
                    onSelect={(val) => {
                      const next = val as EducationLevel;
                      if (next === "others") {
                        updateData({
                          educationLevel: next,
                          board: null,
                          boardRegion: null,
                          subjects: [],
                          subjectDetails: [],
                          strongSubjects: [],
                          weakSubjects: [],
                        });
                      } else {
                        updateData({ educationLevel: next });
                      }
                    }}
                  />
                ))}
              </div>
              {isOthers && (
                <p className="mt-5 p-4 rounded-xl bg-primary-50 dark:bg-primary-950/60 border border-primary-200 dark:border-primary-800 text-sm text-primary-800 dark:text-primary-200">
                  No board, state, or fixed subject selection is required for <strong>Others</strong>. Click <strong>Complete Setup</strong> to go straight to your dashboard.
                </p>
              )}
            </div>
          )}

          {/* Step 2: Board Selection (& State if State Board) */}
          {state.currentStep === OnboardingStep.BOARD_SELECTION && (
            <div className="animate-fade-in">
              <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                Select your education board
              </h2>
              <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                Subjects load dynamically for your class and board.
              </p>
              <div className="space-y-3" role="listbox" aria-label="Select your board">
                {BOARDS.map((board) => (
                  <SelectableCard
                    key={board.value}
                    value={board.value}
                    label={board.label}
                    description={board.description}
                    selected={state.data.board === board.value}
                    onSelect={(val) => {
                      const nextBoard = val as Board;
                      updateData({
                        board: nextBoard,
                        boardRegion: nextBoard === "STATE_BOARD" ? state.data.boardRegion : null,
                        subjects: [],
                        subjectDetails: [],
                        strongSubjects: [],
                        weakSubjects: [],
                      });
                    }}
                  />
                ))}
              </div>

              {state.data.board === "STATE_BOARD" && (
                <div className="mt-6">
                  <h3 className="text-base font-semibold text-surface-800 dark:text-surface-100 mb-2">
                    Select your state
                  </h3>
                  {statesLoading ? (
                    <LoadingSpinner size="sm" label="Loading states…" />
                  ) : statesError ? (
                    <ErrorState message={statesError} onRetry={fetchStates} />
                  ) : (
                    <SearchableSelect
                      options={states.map((s) => ({ value: s.code, label: s.name }))}
                      value={state.data.boardRegion}
                      onChange={(value) => updateData({ boardRegion: value })}
                      placeholder="Search for your state…"
                      label="State"
                      ariaLabel="Select your state"
                    />
                  )}
                </div>
              )}
            </div>
          )}

          {/* Step 3: Dynamic Subject Selection */}
          {state.currentStep === OnboardingStep.SUBJECT_SELECTION && (
            <div className="animate-fade-in">
              <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                Your Subjects
              </h2>
              <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                Loaded dynamically for {state.data.educationLevel?.replace("class_", "Class ")} ·{" "}
                {state.data.board === "STATE_BOARD" ? "State Board" : state.data.board}
                {state.data.boardRegion ? ` (${state.data.boardRegion})` : ""}
              </p>

              {subjectsLoading ? (
                <LoadingSpinner size="lg" label="Loading subjects…" />
              ) : subjectsError ? (
                <ErrorState message={subjectsError} onRetry={fetchSubjects} />
              ) : state.data.subjectDetails.length === 0 ? (
                <p className="text-sm text-surface-500 dark:text-surface-400">
                  No subjects found for this selection. Go back and choose a different combination.
                </p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {state.data.subjectDetails.map((subj) => (
                    <div
                      key={subj.code}
                      className="flex items-center gap-3 px-4 py-3.5 rounded-xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900"
                    >
                      <div className="w-8 h-8 rounded-lg gradient-primary text-white text-xs font-bold flex items-center justify-center flex-shrink-0">
                        {subj.name.charAt(0)}
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-sm text-surface-900 dark:text-white truncate">
                          {subj.name}
                        </p>
                        {subj.category && (
                          <p className="text-xs text-surface-500 dark:text-surface-400">
                            {subj.category}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Step 4: Strong & Weak Subjects */}
          {state.currentStep === OnboardingStep.STRONG_WEAK_SUBJECTS && (
            <div className="animate-fade-in">
              <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                Strong &amp; Weak Subjects
              </h2>
              <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                Optional: tag subjects you feel confident in and subjects where you want extra focus. These selections cannot overlap.
              </p>
              <div className="space-y-3">
                {state.data.subjectDetails.map((subj) => {
                  const isStrong = state.data.strongSubjects.includes(subj.code);
                  const isWeak = state.data.weakSubjects.includes(subj.code);
                  return (
                    <div
                      key={subj.code}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3.5 rounded-xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900"
                    >
                      <div>
                        <p className="font-medium text-sm text-surface-900 dark:text-white">
                          {subj.name}
                        </p>
                        {subj.category && (
                          <p className="text-xs text-surface-500 dark:text-surface-400">
                            {subj.category}
                          </p>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => toggleStrong(subj.code)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
                            isStrong
                              ? "bg-accent-500 text-white border-accent-500"
                              : "border-surface-300 dark:border-surface-700 text-surface-600 dark:text-surface-300 hover:border-accent-400"
                          }`}
                        >
                          Strong
                        </button>
                        <button
                          type="button"
                          onClick={() => toggleWeak(subj.code)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
                            isWeak
                              ? "bg-warning-500 text-white border-warning-500"
                              : "border-surface-300 dark:border-surface-700 text-surface-600 dark:text-surface-300 hover:border-warning-400"
                          }`}
                        >
                          Weak
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {validationErrors.length > 0 && (
          <div
            className="mt-4 p-3 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400"
            role="alert"
          >
            {validationErrors.map((err, i) => (
              <p key={i}>{err}</p>
            ))}
          </div>
        )}

        {state.submitError && (
          <div
            className="mt-4 p-3 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400"
            role="alert"
          >
            {state.submitError}
          </div>
        )}

        <div className="flex items-center justify-between mt-8 pt-4 border-t border-surface-200 dark:border-surface-800">
          <div>
            {state.currentStepIndex > 0 && (
              <Button variant="ghost" onClick={goBack}>
                ← Back
              </Button>
            )}
          </div>
          <div>
            {isLastStep ? (
              <Button
                variant="primary"
                size="lg"
                isLoading={state.isSubmitting}
                onClick={handleSubmit}
              >
                Complete Setup
              </Button>
            ) : (
              <Button variant="primary" onClick={handleNext}>
                Continue →
              </Button>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
