/* ============================================
   EduMentorAI — Phase 5 Learning Intelligence,
   Concept Graph & Personalized Roadmap Client
   ============================================ */

import { apiClient } from "./client";

export interface RoadmapItem {
  concept_id?: string | null;
  concept_label: string;
  subject_code?: string | null;
  chapter_name?: string | null;
  topic_name?: string | null;
  category:
    | "completed"
    | "current"
    | "upcoming"
    | "prerequisite"
    | "weak"
    | "needs_revision"
    | "recommended"
    | "mastered";
  learning_status: string;
  priority_score: number;
  reason: string;
  estimated_minutes: number;
  difficulty: string;
  locked_by_prerequisites: string[];
  postponed: boolean;
}

export interface TimePlan {
  scenario: "very_limited" | "limited" | "sufficient" | "abundant";
  needs_priority_choice: boolean;
  available_minutes: number;
  estimated_needed_minutes: number;
  guidance: string;
  suggested_options: string[];
}

export interface RecommendedNext {
  concept_label?: string;
  subject_code?: string | null;
  chapter_name?: string | null;
  topic_name?: string | null;
  priority_score?: number;
  reason?: string;
  estimated_minutes?: number;
  action?: "learn" | "revise";
}

export interface SubjectProgress {
  subject_code: string;
  total: number;
  mastered: number;
  needs_revision: number;
  in_progress: number;
  progress_pct: number;
}

export interface StudentRoadmapPayload {
  roadmap_id: string;
  version: number;
  available_minutes_per_day: number;
  time_plan: TimePlan;
  priority_mode?: string | null;
  recommended_next: RecommendedNext;
  subject_progress: SubjectProgress[];
  items: RoadmapItem[];
  summary_counts: Record<string, number>;
  note: string;
}

export async function getStudentRoadmap(params?: {
  available_minutes_per_day?: number;
  priority_mode?: string | null;
}): Promise<StudentRoadmapPayload> {
  const qs = new URLSearchParams();
  if (params?.available_minutes_per_day) {
    qs.set("available_minutes_per_day", String(params.available_minutes_per_day));
  }
  if (params?.priority_mode) {
    qs.set("priority_mode", params.priority_mode);
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiClient.get<StudentRoadmapPayload>(`/api/v1/student/roadmap${suffix}`);
}

export async function refreshStudentRoadmap(payload: {
  available_minutes_per_day?: number;
  priority_mode?: string | null;
}): Promise<StudentRoadmapPayload> {
  return apiClient.post<StudentRoadmapPayload>("/api/v1/student/roadmap/refresh", payload);
}

export async function getRoadmapNext(): Promise<{
  recommended_next: RecommendedNext;
  time_plan: TimePlan;
}> {
  return apiClient.get("/api/v1/student/roadmap/next");
}

export interface StudyPlanDay {
  day: number;
  topic: string;
  subtopics?: string[];
  goal: string;
  type: "learn" | "practice" | "revision" | "assessment" | string;
  tasks: string[];
  estimated_minutes: number;
}

export interface GeneratedStudyPlan {
  mode: "class_subject" | "topic";
  target: string;
  level_label: string;
  board_label: string;
  title: string;
  difficulty: string;
  recommended_days: number;
  recommended_hours_per_day: number;
  total_expected_hours: number;
  selected_days: number;
  selected_hours_per_day?: number;
  summary: string;
  days: StudyPlanDay[];
}

export async function generateStudyPlan(payload: {
  mode: "class_subject" | "topic";
  subject?: string;
  topic?: string;
  target_days?: number;
  hours_per_day?: number;
}): Promise<GeneratedStudyPlan> {
  return apiClient.post<GeneratedStudyPlan>("/api/v1/student/roadmap/generate-plan", payload);
}

export interface ProgressOverviewPayload {
  overall_progress_pct: number;
  lessons_total: number;
  lessons_completed: number;
  documents_count: number;
  videos_count?: number;
  assessments_taken: number;
  average_assessment_score: number | null;
  current_streak_days: number;
  weekly_activity: { date: string; label: string; count: number }[];
  subject_progress: SubjectProgress[];
  assessment_history: {
    id: string;
    percentage: number;
    total_score: number;
    max_score: number;
    evaluated_at: string;
  }[];
  mastery: {
    concepts: {
      concept_label: string;
      status: string;
      accuracy_pct: number;
      graded_attempts: number;
      reason: string;
    }[];
    summary_counts: Record<string, number>;
    total_events: number;
    revision_recommendations: string[];
  };
  recommendations: {
    concept_label: string;
    subject_code?: string | null;
    category?: string;
    estimated_minutes: number;
    reason: string;
  }[];
  recent_activity: { id: string; event_type: string; created_at: string }[];
}

export async function getProgressOverview(): Promise<ProgressOverviewPayload> {
  return apiClient.get<ProgressOverviewPayload>("/api/v1/student/progress/overview");
}
