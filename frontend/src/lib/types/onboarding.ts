/* ============================================
   EduMentorAI — Phase 1 Onboarding Types
   ============================================ */

import type { Board, CurriculumSubject, EducationLevel } from "./index";

export enum OnboardingStep {
  CLASS_SELECTION = "class_selection",
  BOARD_SELECTION = "board_selection",
  SUBJECT_SELECTION = "subject_selection",
  STRONG_WEAK_SUBJECTS = "strong_weak_subjects",
}

export const CLASS_STEPS: OnboardingStep[] = [
  OnboardingStep.CLASS_SELECTION,
  OnboardingStep.BOARD_SELECTION,
  OnboardingStep.SUBJECT_SELECTION,
  OnboardingStep.STRONG_WEAK_SUBJECTS,
];

/** Special case: "Others" skips board, state, subjects, strong and weak subjects */
export const OTHERS_STEPS: OnboardingStep[] = [OnboardingStep.CLASS_SELECTION];

export interface OnboardingData {
  educationLevel: EducationLevel | null;
  educationCategory?: string | null;
  streamDetail?: string | null;
  board: Board | null;
  boardRegion: string | null;
  subjects: string[];
  subjectDetails: CurriculumSubject[];
  strongSubjects: string[];
  weakSubjects: string[];
}

export const INITIAL_ONBOARDING_DATA: OnboardingData = {
  educationLevel: null,
  educationCategory: null,
  streamDetail: null,
  board: null,
  boardRegion: null,
  subjects: [],
  subjectDetails: [],
  strongSubjects: [],
  weakSubjects: [],
};

export interface StepValidation {
  isValid: boolean;
  errors: string[];
}
