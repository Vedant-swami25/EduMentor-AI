"use client";

/* ============================================
   EduMentorAI — Phase 1 Onboarding Hook
   ============================================ */

import { useState, useCallback, useEffect, useMemo } from "react";
import {
  CLASS_STEPS,
  INITIAL_ONBOARDING_DATA,
  OTHERS_STEPS,
  OnboardingStep,
  type OnboardingData,
  type StepValidation,
} from "@/lib/types/onboarding";

const STORAGE_KEY = "edumentor_onboarding_state_v1";

function saveToSession(data: OnboardingData, stepIndex: number) {
  if (typeof window === "undefined") return;
  try {
    sessionStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ data, stepIndex, timestamp: Date.now() })
    );
  } catch {
    // Ignore storage errors
  }
}

export function clearOnboardingSession() {
  if (typeof window === "undefined") return;
  try {
    sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage errors
  }
}

export function validateStep(
  step: OnboardingStep,
  data: OnboardingData
): StepValidation {
  const errors: string[] = [];

  switch (step) {
    case OnboardingStep.CLASS_SELECTION:
      if (!data.educationLevel) errors.push("Please select your class or Others");
      break;
    case OnboardingStep.BOARD_SELECTION:
      if (!data.board) errors.push("Please select your education board");
      if (data.board === "STATE_BOARD" && !data.boardRegion) {
        errors.push("Please select your state");
      }
      break;
    case OnboardingStep.SUBJECT_SELECTION:
      if (data.subjects.length === 0) {
        errors.push("Subjects must be loaded before continuing");
      }
      break;
    case OnboardingStep.STRONG_WEAK_SUBJECTS: {
      const overlap = data.strongSubjects.filter((s) =>
        data.weakSubjects.includes(s)
      );
      if (overlap.length > 0) {
        errors.push("A subject cannot be marked as both strong and weak");
      }
      break;
    }
  }

  return { isValid: errors.length === 0, errors };
}

export function useOnboarding() {
  const [data, setData] = useState<OnboardingData>({ ...INITIAL_ONBOARDING_DATA });
  const [stepIndex, setStepIndex] = useState(0);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const steps = useMemo(() => {
    if (data.educationLevel === "others") return OTHERS_STEPS;
    return CLASS_STEPS;
  }, [data.educationLevel]);

  const safeStepIndex = Math.min(stepIndex, steps.length - 1);
  const currentStep = steps[safeStepIndex] || OnboardingStep.CLASS_SELECTION;

  useEffect(() => {
    saveToSession(data, safeStepIndex);
  }, [data, safeStepIndex]);

  const updateData = useCallback((updates: Partial<OnboardingData>) => {
    setData((prev) => ({ ...prev, ...updates }));
  }, []);

  const goNext = useCallback(() => {
    const validation = validateStep(currentStep, data);
    if (!validation.isValid) return validation;
    if (safeStepIndex < steps.length - 1) {
      setStepIndex(safeStepIndex + 1);
    }
    return validation;
  }, [currentStep, data, safeStepIndex, steps.length]);

  const goBack = useCallback(() => {
    if (safeStepIndex > 0) {
      setStepIndex(safeStepIndex - 1);
    }
  }, [safeStepIndex]);

  return {
    state: {
      currentStep,
      currentStepIndex: safeStepIndex,
      totalSteps: steps.length,
      data,
      steps,
      isSubmitting,
      submitError,
    },
    updateData,
    goNext,
    goBack,
    setIsSubmitting,
    setSubmitError,
    clearSession: clearOnboardingSession,
  };
}
