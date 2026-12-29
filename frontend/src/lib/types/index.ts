/* ============================================
   EduMentorAI — Phase 1 Type Definitions
   Aligned 1:1 with FastAPI backend schemas.
   ============================================ */

export interface ApiError {
  success: false;
  message: string;
  code?: string;
  details?: Record<string, unknown>;
  statusCode: number;
}

// ─── Authentication ──────────────────────────

export interface User {
  id: string;
  email: string;
  name: string;
  avatar_url?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  token_type: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  name: string;
  email: string;
  password: string;
  confirm_password: string;
}

export interface ForgotPasswordResponse {
  message: string;
  delivery_mode: string;
  reset_token?: string | null;
}

// ─── Student Profile & Onboarding ────────────

export type EducationLevel =
  | "class_1"
  | "class_2"
  | "class_3"
  | "class_4"
  | "class_5"
  | "class_6"
  | "class_7"
  | "class_8"
  | "class_9"
  | "class_10"
  | "class_11"
  | "class_12"
  | "others";

export type Board = "CBSE" | "ICSE" | "STATE_BOARD" | "OTHER";

export type ThemePreference = "light" | "dark" | "system";

export interface CurriculumSubject {
  code: string;
  name: string;
  category?: string | null;
  class_id: string;
  state_code?: string | null;
  is_sample?: boolean;
}

export interface StudentProfile {
  user_id: string;
  education_level: EducationLevel;
  board?: Board | null;
  board_region?: string | null;
  subjects: string[];
  subject_details: CurriculumSubject[];
  strong_subjects: string[];
  weak_subjects: string[];
  learning_objectives: string[];
  preferred_language: string;
  teaching_style: string[];
  available_learning_time: string;
  custom_learning_time?: number | null;
  desired_depth: string;
  existing_knowledge: string;
  additional_context?: string | null;
  onboarding_completed: boolean;
  theme_preference: ThemePreference;
  created_at: string;
  updated_at: string;
}

export interface StudentProfileCreatePayload {
  education_level: EducationLevel;
  board?: Board | null;
  board_region?: string | null;
  subjects?: string[];
  strong_subjects?: string[];
  weak_subjects?: string[];
  additional_context?: string | null;
  theme_preference?: ThemePreference;
}

export interface OnboardingStatus {
  onboarding_completed: boolean;
  education_level?: EducationLevel | null;
  board?: Board | null;
  board_region?: string | null;
}

export interface ActivityEvent {
  id: string;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface StudentDashboard {
  user_name: string;
  user_email: string;
  profile: StudentProfile | null;
  total_subjects: number;
  strong_count: number;
  weak_count: number;
  recent_activity: ActivityEvent[];
  recommendations_status: string;
  recommendations_message: string;
}

// ─── Curriculum ──────────────────────────────

export interface CurriculumBoard {
  code: Board;
  name: string;
  description?: string | null;
}

export interface StateBoard {
  code: string;
  name: string;
  board_code: Board;
}

export interface ClassLevelItem {
  id: string;
  level: number;
  board_code: Board;
}

export interface Chapter {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  subject_code: string;
  order_idx: number;
  is_sample: boolean;
}

export interface Topic {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  chapter_id: string;
  order_idx: number;
  is_sample: boolean;
}

export interface Concept {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  topic_id: string;
  order_idx: number;
  is_sample: boolean;
}
