/* ============================================
   EduMentorAI — Student Profile & Dashboard API
   Aligned with backend /api/v1/students/* routes
   ============================================ */

import { apiClient } from "./client";
import type {
  OnboardingStatus,
  StudentDashboard,
  StudentProfile,
  StudentProfileCreatePayload,
  ThemePreference,
} from "@/lib/types";

export async function getStudentProfile(): Promise<StudentProfile> {
  return apiClient.get<StudentProfile>("/api/v1/students/profile");
}

export async function createStudentProfile(
  data: StudentProfileCreatePayload
): Promise<StudentProfile> {
  return apiClient.post<StudentProfile>("/api/v1/students/profile", data);
}

export async function updateStudentProfile(data: {
  preferred_language?: string;
  theme_preference?: ThemePreference;
  strong_subjects?: string[];
  weak_subjects?: string[];
}): Promise<StudentProfile> {
  return apiClient.patch<StudentProfile>("/api/v1/students/profile", data);
}

export async function getOnboardingStatus(): Promise<OnboardingStatus> {
  return apiClient.get<OnboardingStatus>("/api/v1/students/profile/onboarding-status");
}

export async function getStudentDashboard(): Promise<StudentDashboard> {
  return apiClient.get<StudentDashboard>("/api/v1/students/dashboard");
}
