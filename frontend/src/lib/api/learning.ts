/* ============================================
   EduMentorAI — Phase 4 Interactive Learning,
   Recovery, Assessment & Mastery API Client
   ============================================ */

import { apiClient } from "./client";

export interface Checkpoint {
  id: string;
  lesson_id: string;
  segment_id?: string | null;
  order_idx: number;
  timestamp_sec?: number | null;
  concept_label: string;
  question: string;
  question_type: string;
  options_json: string[];
  difficulty: string;
  max_marks: number;
  required: boolean;
  answered?: boolean;
  latest_answer?: string | null;
  correctness_status?: string | null;
  feedback?: string | null;
  correct_explanation?: string | null;
}

export interface RecoveryAttemptView {
  session_id: string;
  attempt_id: string;
  attempt_number: number;
  max_attempts: number;
  strategy: string;
  alternative_explanation: string;
  recovery_question: string;
  status: string;
}

export interface MisconceptionView {
  id: string;
  concept_label?: string;
  error_category: string;
  description: string;
  confidence_score: number;
  confidence_level: "high" | "medium" | "low";
  clarifying_question?: string | null;
  recommended_strategy: string;
  resolved?: boolean;
  created_at?: string;
}

export interface CheckpointSubmitResult {
  response_id: string;
  attempt_number: number;
  evaluation: {
    score: number;
    max_score: number;
    correctness_status: "correct" | "partial" | "incorrect" | "unclear";
    feedback: string;
    correct_explanation: string;
    missing_concepts: string[];
    error_category?: string | null;
    suggested_next_action: string;
    evaluation_method: string;
  };
  misconception?: MisconceptionView | null;
  recovery?: RecoveryAttemptView | null;
}

export interface RecoverySubmitResult {
  session_id: string;
  status: "active" | "resolved" | "needs_revision";
  attempts_count: number;
  max_attempts: number;
  evaluation: {
    score: number;
    correctness_status: string;
    feedback: string;
  };
  summary?: string | null;
  prerequisite_recommendation?: string | null;
  next_recovery?: RecoveryAttemptView | null;
}

export interface ConceptMasteryItem {
  concept_label: string;
  subject_code?: string | null;
  status:
    | "not_started"
    | "in_progress"
    | "practicing"
    | "needs_revision"
    | "demonstrating_understanding"
    | "mastered";
  reason: string;
  accuracy_pct: number;
  graded_attempts: number;
  distinct_sources: number;
  open_misconceptions: number;
  recovery_sessions: number;
}

export interface StudentProgressPayload {
  mastery: {
    concepts: ConceptMasteryItem[];
    summary_counts: Record<string, number>;
    total_events: number;
    total_misconceptions: number;
    total_recovery_sessions: number;
    revision_recommendations: string[];
    note: string;
  };
  recovery_history: {
    id: string;
    concept_label: string;
    status: string;
    attempts_count: number;
    max_attempts: number;
    strategies_used: string[];
    summary?: string | null;
    prerequisite_recommendation?: string | null;
  }[];
}

export interface AssessmentQuestion {
  id: string;
  order_idx: number;
  concept_label: string;
  question_type: string;
  question_text: string;
  options_json: string[];
  marks: number;
}

export interface AssessmentRecord {
  id: string;
  lesson_id?: string | null;
  topic: string;
  assessment_type: string;
  difficulty: string;
  learning_mode: string;
  language: string;
  total_marks: number;
  time_limit_minutes?: number | null;
  unlocked: boolean;
  unlock_reason: string;
  status: string;
  questions?: AssessmentQuestion[];
}

export interface AssessmentResultRecord {
  id: string;
  assessment_id: string;
  total_score: number;
  max_score: number;
  percentage: number;
  correct_count: number;
  partial_count: number;
  incorrect_count: number;
  concept_breakdown_json: Record<
    string,
    { score: number; max_score: number; percentage: number }
  >;
  strong_concepts_json: string[];
  weak_concepts_json: string[];
  recommendations_json: string[];
  question_reviews_json: {
    question_id: string;
    question_text: string;
    concept_label: string;
    student_answer: string;
    expected_answer: string;
    marks_awarded: number;
    max_marks: number;
    correctness_status: string;
    feedback: string;
    explanation: string;
    rubric: string;
    missing_concepts: string[];
  }[];
  was_duplicate?: boolean;
}

export async function generateCheckpoints(lessonId: string): Promise<Checkpoint[]> {
  return apiClient.post<Checkpoint[]>(
    `/api/v1/learning/checkpoints/${encodeURIComponent(lessonId)}/generate`
  );
}

export async function listCheckpoints(lessonId: string): Promise<Checkpoint[]> {
  return apiClient.get<Checkpoint[]>(
    `/api/v1/learning/checkpoints?lesson_id=${encodeURIComponent(lessonId)}`
  );
}

export async function submitCheckpointAnswer(payload: {
  checkpoint_id: string;
  answer_text: string;
  language: string;
  prevent_duplicate?: boolean;
}): Promise<CheckpointSubmitResult> {
  return apiClient.post<CheckpointSubmitResult>("/api/v1/learning/responses", payload);
}

export async function submitRecoveryAnswer(payload: {
  session_id: string;
  attempt_id: string;
  student_answer: string;
  language: string;
}): Promise<RecoverySubmitResult> {
  return apiClient.post<RecoverySubmitResult>("/api/v1/learning/recovery", payload);
}

export async function getStudentProgress(): Promise<StudentProgressPayload> {
  return apiClient.get<StudentProgressPayload>("/api/v1/student/progress");
}

export async function listStudentMisconceptions(): Promise<MisconceptionView[]> {
  const res = await apiClient.get<{ misconceptions: MisconceptionView[] }>(
    "/api/v1/student/misconceptions"
  );
  return res.misconceptions;
}

export async function listAssessments(): Promise<AssessmentRecord[]> {
  return apiClient.get<AssessmentRecord[]>("/api/v1/assessments");
}

export async function createAssessment(payload: {
  topic: string;
  assessment_type: string;
  difficulty: string;
  question_count: number;
  marks_per_question?: number;
  time_limit_minutes?: number | null;
  language?: string;
}): Promise<AssessmentRecord> {
  return apiClient.post<AssessmentRecord>("/api/v1/assessments", payload);
}

export async function startAssessment(assessmentId: string): Promise<AssessmentRecord> {
  return apiClient.post<AssessmentRecord>(
    `/api/v1/assessments/${encodeURIComponent(assessmentId)}/start`
  );
}

export async function submitAssessment(
  assessmentId: string,
  payload: { answers: Record<string, string>; idempotency_key: string }
): Promise<AssessmentResultRecord> {
  return apiClient.post<AssessmentResultRecord>(
    `/api/v1/assessments/${encodeURIComponent(assessmentId)}/submit`,
    payload
  );
}

export async function getAssessmentResults(
  assessmentId: string
): Promise<AssessmentResultRecord[]> {
  return apiClient.get<AssessmentResultRecord[]>(
    `/api/v1/assessments/${encodeURIComponent(assessmentId)}/results`
  );
}
