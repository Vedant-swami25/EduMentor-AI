/* ============================================
   EduMentorAI — Phase 3 Media, TTS, Avatar & Video API Client
   Uses Authorization header (never exposes tokens in URLs).
   ============================================ */

import { apiClient, getStoredToken } from "./client";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface TTSStatus {
  provider: string;
  status: "READY" | "NOT_CONFIGURED" | "FREE_TIER_UNCONFIRMED" | "DISABLED";
  configured: boolean;
  enabled: boolean;
  primary_model: string;
  fallback_model: string;
  free_tier_only: boolean;
  free_tier_confirmed: boolean;
  auto_paid_fallback: boolean;
  limits: {
    max_rpm: number;
    max_rpd: number;
    max_segment_chars: number;
  };
}

export interface VoiceProfile {
  voice_id: string;
  display_name: string;
  tone: string;
  style_hint: string;
  recommended_languages: string[];
  gender_hint: string;
}

export interface AvatarConfig {
  id: string;
  display_name: string;
  engine_type: string;
  description: string;
  recommended_voice_id: string;
  style_json: Record<string, unknown>;
  is_active: boolean;
}

export interface LessonSegment {
  id: string;
  lesson_id: string;
  order_idx: number;
  part_number: number;
  title: string;
  narration_text: string;
  caption_text: string;
  visual_type: string;
  visual_description: string;
  layout_type: string;
  avatar_expression: string;
  avatar_gesture: string;
  duration_estimate_sec: number;
  audio_asset_id?: string | null;
  status: string;
  error_message?: string | null;
}

export interface MediaJob {
  id: string;
  lesson_id: string;
  status:
    | "queued"
    | "planning"
    | "script_generation"
    | "audio_generation"
    | "avatar_rendering"
    | "video_composition"
    | "completed"
    | "failed"
    | "cancelled";
  progress_pct: number;
  current_stage: string;
  current_segment_idx?: number | null;
  total_segments: number;
  voice_id: string;
  avatar_id: string;
  language: string;
  failed_segment_ids_json: string[];
  output_video_ids_json: string[];
  metrics_json: Record<string, unknown>;
  error_message?: string | null;
  error_code?: string | null;
  is_duplicate?: boolean;
}

export interface VideoAsset {
  id: string;
  lesson_id: string;
  part_number: number;
  total_parts: number;
  width: number;
  height: number;
  fps: number;
  duration_sec: number;
  file_size: number;
  avatar_id: string;
  language: string;
  voice_id: string;
  lipsync_method: string;
  status: string;
  has_captions: boolean;
  has_thumbnail: boolean;
}

export async function getTTSStatus(): Promise<TTSStatus> {
  return apiClient.get<TTSStatus>("/api/v1/teaching/tts/status");
}

export async function getTTSVoices(language?: string): Promise<VoiceProfile[]> {
  const qs = language ? `?language=${encodeURIComponent(language)}` : "";
  const res = await apiClient.get<{ voices: VoiceProfile[] }>(
    `/api/v1/teaching/tts/voices${qs}`
  );
  return res.voices;
}

export async function listAvatarConfigs(): Promise<AvatarConfig[]> {
  return apiClient.get<AvatarConfig[]>("/api/v1/teaching/avatar/configs");
}

export async function buildLessonScript(lessonId: string): Promise<LessonSegment[]> {
  return apiClient.post<LessonSegment[]>(
    `/api/v1/teaching/lessons/${encodeURIComponent(lessonId)}/script`
  );
}

export async function getLessonSegments(lessonId: string): Promise<LessonSegment[]> {
  return apiClient.get<LessonSegment[]>(
    `/api/v1/teaching/lessons/${encodeURIComponent(lessonId)}/segments`
  );
}

export async function createVideoJob(payload: {
  lesson_id: string;
  voice_id: string;
  avatar_id: string;
  language: string;
}): Promise<MediaJob> {
  return apiClient.post<MediaJob>("/api/v1/teaching/video-jobs", payload);
}

export async function getVideoJob(jobId: string): Promise<MediaJob> {
  return apiClient.get<MediaJob>(`/api/v1/teaching/video-jobs/${encodeURIComponent(jobId)}`);
}

export async function cancelVideoJob(jobId: string): Promise<MediaJob> {
  return apiClient.delete<MediaJob>(`/api/v1/teaching/video-jobs/${encodeURIComponent(jobId)}`);
}

export async function retryFailedVideoJob(jobId: string): Promise<MediaJob> {
  return apiClient.post<MediaJob>(
    `/api/v1/teaching/video-jobs/${encodeURIComponent(jobId)}/retry-failed`
  );
}

export async function listLessonMedia(lessonId: string): Promise<{
  videos: VideoAsset[];
}> {
  return apiClient.get<{ videos: VideoAsset[] }>(
    `/api/v1/teaching/media/lessons/${encodeURIComponent(lessonId)}`
  );
}

export async function fetchAuthenticatedMediaBlobUrl(path: string): Promise<string> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE_URL}${path}`, { headers });
  if (!res.ok) {
    throw new Error(`Failed to fetch media (${res.status})`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}
