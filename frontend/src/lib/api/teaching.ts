/* ============================================
   EduMentorAI — Phase 2 Teaching Room API Client
   Aligned with /api/v1/teaching/* routes.
   ============================================ */

import { apiClient, attemptTokenRefresh, clearTokens, getStoredToken } from "./client";
import { API_BASE_URL } from "./config";

export type LearningMode = "basic_overview" | "for_exam" | "topic_mastery";
export type AnswerSource = "document_only" | "general_knowledge" | "hybrid";
export type LanguageCode = "en" | "hi" | "hinglish" | "mr";

export interface TeachingDocument {
  id: string;
  user_id: string;
  stored_file_id: string;
  title: string;
  mime_type: string;
  page_count: number;
  status: "uploaded" | "queued" | "processing" | "ocr_required" | "embedding" | "ready" | "failed";
  ocr_required: boolean;
  ocr_used: boolean;
  error_message?: string | null;
  structure_json: {
    chapters?: string[];
    topics?: string[];
    definitions_count?: number;
    formulas_count?: number;
    examples_count?: number;
    tables_count?: number;
    sections_count?: number;
    has_uncertain_structure?: boolean;
  };
  chunk_count: number;
  embedded_chunk_count: number;
  is_duplicate: boolean;
  created_at: string;
  updated_at: string;
}

export interface DocumentSection {
  id: string;
  title: string;
  level: number;
  section_type: string;
  start_page: number;
  end_page?: number | null;
  uncertain: boolean;
  order_idx: number;
}

export interface StructuredLesson {
  lesson_title: string;
  learning_objectives: string[];
  prerequisite_knowledge: string[];
  introduction: string;
  simple_explanation?: string;
  detailed_explanation?: string;
  definitions?: string[];
  formulas?: string[];
  main_concepts: { title: string; explanation: string }[];
  step_by_step_explanations: { step_number: number; heading: string; detail: string }[];
  examples: string[];
  real_world_applications: string[];
  common_mistakes: string[];
  important_points?: string[];
  knowledge_check_questions: {
    question: string;
    options: string[];
    answer_hint: string;
  }[];
  summary: string[];
  suggested_next_topic: string;
}

export interface SourceCitation {
  source_number: number;
  document_id: string;
  document_title: string;
  page_number: number;
  section_title?: string | null;
  similarity: number;
  excerpt: string;
}

export interface OrchestratorResponse<T = Record<string, unknown>> {
  success: boolean;
  data: T;
  providers_used: string[];
  grounded: boolean;
  error?: string | null;
  error_code?: string | null;
}

export interface ProviderStatusPayload {
  primary_brain: string;
  providers: Record<
    string,
    {
      provider: string;
      model: string;
      configured: boolean;
      status: string;
      ocr_model?: string;
      ocr_enabled?: boolean;
      embedding_model?: string;
      embedding_dim?: number;
    }
  >;
}

export async function getProvidersStatus(): Promise<ProviderStatusPayload> {
  return apiClient.get<ProviderStatusPayload>("/api/v1/teaching/providers/status");
}

export interface LibraryResourceItem {
  id: string;
  entity_id: string;
  origin: "uploaded" | "generated";
  content_type: "uploaded_document" | "notes" | "video";
  title: string;
  subtitle: string;
  status: string;
  open_href: string;
  download_path?: string | null;
  created_at: string;
}

export async function listUnifiedLibrary(): Promise<{
  items: LibraryResourceItem[];
  total: number;
}> {
  return apiClient.get("/api/v1/teaching/library");
}

export async function listTeachingDocuments(): Promise<{
  documents: TeachingDocument[];
  total: number;
}> {
  return apiClient.get("/api/v1/teaching/documents?page=1&page_size=50");
}

export async function uploadTeachingDocument(file: File): Promise<TeachingDocument> {
  const sendUpload = async (token: string | null): Promise<Response> => {
    const formData = new FormData();
    formData.append("file", file);
    // Do NOT set Content-Type manually; the browser adds the multipart boundary.
    const headers: Record<string, string> = {};
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return fetch(`${API_BASE_URL}/api/v1/teaching/documents`, {
      method: "POST",
      headers,
      body: formData,
    });
  };

  let res: Response;
  try {
    res = await sendUpload(getStoredToken());
    if (res.status === 401) {
      const refreshed = await attemptTokenRefresh();
      if (refreshed) {
        res = await sendUpload(getStoredToken());
      } else {
        clearTokens();
        throw new Error("Session expired. Please sign in again.");
      }
    }
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("Session expired")) {
      throw err;
    }
    throw new Error("Could not reach the server to upload this file. Please try again.");
  }

  let body: Record<string, unknown> | null = null;
  try {
    body = (await res.json()) as Record<string, unknown>;
  } catch {
    body = null;
  }

  if (!res.ok) {
    const detail =
      typeof body?.detail === "string"
        ? body.detail
        : typeof body?.message === "string"
        ? body.message
        : res.status === 413
        ? "This file is too large to upload."
        : res.status === 503
        ? "File storage is temporarily unavailable. Please try again later."
        : `File upload failed (status ${res.status}).`;
    throw new Error(detail);
  }

  if (!body) {
    throw new Error("Unexpected response from server after upload.");
  }
  return body as unknown as TeachingDocument;
}

export async function getDocumentStructure(docId: string): Promise<DocumentSection[]> {
  return apiClient.get<DocumentSection[]>(
    `/api/v1/teaching/documents/${encodeURIComponent(docId)}/structure`
  );
}

export async function retryDocumentProcessing(docId: string): Promise<TeachingDocument> {
  return apiClient.post<TeachingDocument>(
    `/api/v1/teaching/documents/${encodeURIComponent(docId)}/retry`
  );
}

export async function deleteTeachingDocument(docId: string): Promise<void> {
  await apiClient.delete(`/api/v1/teaching/documents/${encodeURIComponent(docId)}`);
}

export async function generateTopicLesson(payload: {
  topic: string;
  mode: LearningMode;
  language: LanguageCode;
  document_id?: string | null;
  answer_source: AnswerSource;
  exam_details?: string | null;
}): Promise<
  OrchestratorResponse<{
    lesson_id?: string;
    lesson?: StructuredLesson;
    sources?: SourceCitation[];
    routing_rationale?: string;
  }>
> {
  return apiClient.post("/api/v1/teaching/topics/lesson", payload);
}

export async function markLessonCompleted(lessonId: string): Promise<void> {
  await apiClient.post(
    `/api/v1/teaching/lessons/${encodeURIComponent(lessonId)}/complete`
  );
}

export interface LessonMessage {
  id: string;
  lesson_id: string;
  role: "student" | "teacher";
  intent: string;
  content: string;
  sources_json: SourceCitation[];
  grounded: boolean;
  error_code?: string | null;
  created_at: string;
}

export async function listLessonMessages(lessonId: string): Promise<LessonMessage[]> {
  return apiClient.get<LessonMessage[]>(
    `/api/v1/teaching/lessons/${encodeURIComponent(lessonId)}/messages`
  );
}

export async function sendLessonMessage(
  lessonId: string,
  payload: {
    message: string;
    answer_source: AnswerSource;
    language: LanguageCode;
  }
): Promise<
  OrchestratorResponse<{
    student_message_id?: string;
    teacher_message?: LessonMessage;
  }>
> {
  return apiClient.post(
    `/api/v1/teaching/lessons/${encodeURIComponent(lessonId)}/messages`,
    payload
  );
}

export async function askTeachingQuestion(payload: {
  question: string;
  answer_source: AnswerSource;
  document_ids: string[];
  language: LanguageCode;
}): Promise<
  OrchestratorResponse<{
    answer?: string;
    sources?: SourceCitation[];
    answer_source?: AnswerSource;
    routing_rationale?: string;
  }>
> {
  return apiClient.post("/api/v1/teaching/questions", payload);
}
