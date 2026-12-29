/* ============================================
   EduMentorAI — Phase 3 Media, Local Voice, Avatar & Video API Client
   Uses Authorization header (never exposes tokens in URLs).
   ============================================ */

import { apiClient, getStoredToken } from "./client";
import { API_BASE_URL } from "./config";

export interface TTSStatus {
  provider: string;
  status: "READY" | "NOT_CONFIGURED" | "DISABLED";
  configured: boolean;
  enabled: boolean;
  primary_model: string;
  device: string;
  languages: string[];
  voices_count: number;
  local_inference: boolean;
  limits: {
    max_segment_chars: number;
  };
}

export interface STTStatus {
  provider: string;
  status: "READY" | "NOT_CONFIGURED";
  model: string;
  device: string;
  compute_type: string;
  local_inference: boolean;
  max_audio_seconds: number;
}

export interface STTTranscriptionResult {
  text: string;
  language: string;
  language_probability: number;
  duration_sec: number;
  latency_ms: number;
  is_silent: boolean;
  segments: Array<{ start: number; end: number; text: string }>;
}

export interface AudioAsset {
  id: string;
  lesson_id?: string | null;
  provider: string;
  model: string;
  voice_id: string;
  language: string;
  mime_type: string;
  file_size: number;
  duration_sec: number;
  sample_rate: number;
  is_cached: boolean;
  lipsync_method: string;
  status: string;
}

export interface VoiceProfile {
  voice_id: string;
  display_name: string;
  tone: string;
  style_hint: string;
  recommended_languages: string[];
  gender_hint: string;
  is_default_for_language?: boolean;
}

export interface LanguageVoiceConfig {
  language: string;
  default_voice_id: string | null;
  recommended_order: string[];
  recommended_female: string[];
  recommended_male: string[];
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
  estimated_total_sec?: number | null;
  estimated_remaining_sec?: number | null;
  estimate_source?: "historical" | "approximate" | string | null;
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

export async function getSTTStatus(): Promise<STTStatus> {
  return apiClient.get<STTStatus>("/api/v1/teaching/stt/status");
}

export async function getTTSVoicesWithConfig(
  language?: string
): Promise<{ voices: VoiceProfile[]; language_config?: LanguageVoiceConfig }> {
  const qs = language ? `?language=${encodeURIComponent(language)}` : "";
  return apiClient.get<{ voices: VoiceProfile[]; language_config?: LanguageVoiceConfig }>(
    `/api/v1/teaching/tts/voices${qs}`
  );
}

export async function getTTSVoices(language?: string): Promise<VoiceProfile[]> {
  const res = await getTTSVoicesWithConfig(language);
  return res.voices;
}

export function filterVoicesForLanguage(
  voices: VoiceProfile[],
  language: string
): VoiceProfile[] {
  const norm = (language || "en").toLowerCase().trim();
  return voices.filter((v) =>
    Array.isArray(v.recommended_languages) &&
    v.recommended_languages.map((l) => l.toLowerCase().trim()).includes(norm)
  );
}

export function resolveVoiceSelection(
  compatibleVoices: VoiceProfile[],
  currentVoiceId: string,
  preferKeepCurrent: boolean
): string {
  if (compatibleVoices.length === 0) return "";
  const defaultVoice =
    compatibleVoices.find((v) => v.is_default_for_language)?.voice_id ||
    compatibleVoices[0].voice_id;
  if (
    preferKeepCurrent &&
    currentVoiceId &&
    compatibleVoices.some((v) => v.voice_id === currentVoiceId)
  ) {
    return currentVoiceId;
  }
  return defaultVoice;
}

export async function previewTTSVoice(payload: {
  text: string;
  voice_id?: string;
  language?: string;
}): Promise<AudioAsset> {
  return apiClient.post<AudioAsset>("/api/v1/teaching/tts/preview", payload);
}

export async function transcribeAudioBlob(
  audioBlob: Blob,
  languageHint?: string
): Promise<STTTranscriptionResult> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const ext = audioBlob.type.includes("ogg")
    ? "ogg"
    : audioBlob.type.includes("wav")
    ? "wav"
    : audioBlob.type.includes("mp4")
    ? "m4a"
    : "webm";

  const form = new FormData();
  form.append("file", audioBlob, `recording.${ext}`);
  if (languageHint && languageHint !== "hinglish") {
    form.append("language_hint", languageHint);
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/teaching/stt/transcribe`, {
    method: "POST",
    headers,
    body: form,
  });

  if (!res.ok) {
    let detail = "Could not transcribe your recording. Please try again or type your question.";
    try {
      const body = await res.json();
      if (typeof body?.detail === "string" && body.detail.trim()) {
        detail = body.detail;
      }
    } catch {
      // keep default message
    }
    throw new Error(detail);
  }

  return res.json() as Promise<STTTranscriptionResult>;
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

export interface AutoGenerateVideoPayload {
  topic: string;
  class_level?: number | null;
  board?: string | null;
  subject?: string | null;
  language?: string | null;
  voice_id?: string;
  avatar_id?: string;
}

export interface AutoGenerateVideoResponse {
  lesson_id: string;
  topic: string;
  lesson_title: string;
  language: string;
  complexity: "simple" | "normal" | "complex";
  is_broad_topic: boolean;
  broad_topic_note?: string | null;
  suggested_subtopics: string[];
  estimated_duration_sec: number;
  segment_count: number;
  job: MediaJob;
}

export async function autoGenerateTopicVideo(
  payload: AutoGenerateVideoPayload
): Promise<AutoGenerateVideoResponse> {
  return apiClient.post<AutoGenerateVideoResponse>(
    "/api/v1/teaching/videos/auto-generate",
    payload
  );
}

export async function createVideoJob(payload: {
  lesson_id: string;
  voice_id?: string;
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
