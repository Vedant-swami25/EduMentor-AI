"use client";

/* ============================================
   EduMentorAI — Video Lesson Studio
   Explicit user-triggered workflow:
   1. Check voice narration availability
   2. Pick voice & animated teacher
   3. Build teaching script & preview segments
   4. Generate narrated video lesson (background job)
   5. Watch with synchronized captions & speed controls
   ============================================ */

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import {
  buildLessonScript,
  cancelVideoJob,
  createVideoJob,
  fetchAuthenticatedMediaBlobUrl,
  getLessonSegments,
  getTTSStatus,
  getTTSVoices,
  getVideoJob,
  listAvatarConfigs,
  listLessonMedia,
  retryFailedVideoJob,
  type AvatarConfig,
  type LessonSegment,
  type MediaJob,
  type TTSStatus,
  type VideoAsset,
  type VoiceProfile,
} from "@/lib/api/media";
import type { LanguageCode } from "@/lib/api/teaching";

interface Props {
  lessonId: string;
  language: LanguageCode;
}

const ACTIVE_STATUSES = new Set([
  "queued",
  "planning",
  "script_generation",
  "audio_generation",
  "avatar_rendering",
  "video_composition",
]);

const INTERNAL_MEDIA_RE =
  /nvidia|nemotron|mistral|groq|gemini|mithi|whisper|tts|stt|api[_\s]?key|free[_\s]?tier|google ai studio|billing|quota|d:\\|\/app\/models|ffmpeg|model/i;

function formatMediaMessage(raw: string | null | undefined, fallback: string): string {
  if (!raw) return fallback;
  return INTERNAL_MEDIA_RE.test(raw) ? fallback : raw;
}

const SPEED_OPTIONS = [0.75, 1, 1.25, 1.5, 2];

function LiveSvgAvatarPreview({
  avatarId,
  expression,
}: {
  avatarId: string;
  expression: string;
}) {
  const isArjun = avatarId === "arjun_2d";
  const outfit = isArjun ? "#065F46" : "#1E3A8A";
  const accent = isArjun ? "#34D399" : "#38BDF8";
  const skin = isArjun ? "#E6B48C" : "#F2C6A0";
  const hair = isArjun ? "#1F2937" : "#2B1E19";
  const smilePath =
    expression === "happy" || expression === "encouraging"
      ? "M 48 64 Q 60 73 72 64"
      : expression === "thinking"
      ? "M 51 66 Q 60 64 69 66"
      : "M 49 65 Q 60 70 71 65";

  return (
    <svg
      viewBox="0 0 120 120"
      className="w-24 h-24 rounded-2xl border border-surface-200 dark:border-surface-700 bg-primary-50 dark:bg-surface-950 flex-shrink-0"
      role="img"
      aria-label={`Animated teacher preview: ${isArjun ? "Arjun" : "Ananya"}`}
    >
      <circle cx="60" cy="54" r="42" fill="#FFFFFF" opacity="0.9" />
      <rect x="24" y="84" width="72" height="44" rx="22" fill={outfit} />
      <polygon points="48,84 72,84 60,104" fill="#F8FAFC" />
      <line x1="49" y1="85" x2="60" y2="104" stroke={accent} strokeWidth="2" />
      <line x1="71" y1="85" x2="60" y2="104" stroke={accent} strokeWidth="2" />
      {!isArjun && <rect x="34" y="28" width="52" height="58" rx="24" fill={hair} />}
      <rect x="52" y="72" width="16" height="16" fill={skin} />
      <ellipse cx="60" cy="52" rx="22" ry="26" fill={skin} />
      <path d="M 38 46 Q 60 18 82 46 Q 60 36 38 46 Z" fill={hair} />
      <circle cx="51" cy="50" r="3" fill="#1F2937" />
      <circle cx="69" cy="50" r="3" fill="#1F2937" />
      {!isArjun && (
        <>
          <rect x="44" y="44" width="14" height="12" rx="4" fill="none" stroke="#334155" strokeWidth="1.5" />
          <rect x="62" y="44" width="14" height="12" rx="4" fill="none" stroke="#334155" strokeWidth="1.5" />
        </>
      )}
      <path d={smilePath} fill="none" stroke="#9F3A3A" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
}

export default function MediaTeacherPanel({ lessonId, language }: Props) {
  const { addToast } = useToast();
  const videoRef = useRef<HTMLVideoElement>(null);

  const [ttsStatus, setTtsStatus] = useState<TTSStatus | null>(null);
  const [voices, setVoices] = useState<VoiceProfile[]>([]);
  const [avatars, setAvatars] = useState<AvatarConfig[]>([]);
  const [voiceId, setVoiceId] = useState("charvi");
  const [avatarId, setAvatarId] = useState("ananya_2d");

  const [segments, setSegments] = useState<LessonSegment[]>([]);
  const [buildingScript, setBuildingScript] = useState(false);

  const [job, setJob] = useState<MediaJob | null>(null);
  const [startingJob, setStartingJob] = useState(false);
  const [videos, setVideos] = useState<VideoAsset[]>([]);
  const [activeVideoIdx, setActiveVideoIdx] = useState(0);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [captionsUrl, setCaptionsUrl] = useState<string | null>(null);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);

  useEffect(() => {
    let cancelled = false;
    getTTSStatus()
      .then((res) => {
        if (!cancelled) setTtsStatus(res);
      })
      .catch(() => {});
    getTTSVoices(language)
      .then((list) => {
        if (!cancelled && list.length > 0) {
          setVoices(list);
          setVoiceId((prev) =>
            list.some((v) => v.voice_id === prev) ? prev : list[0].voice_id
          );
        }
      })
      .catch(() => {});
    listAvatarConfigs()
      .then((list) => {
        if (!cancelled && list.length > 0) setAvatars(list);
      })
      .catch(() => {});
    getLessonSegments(lessonId)
      .then((list) => {
        if (!cancelled) setSegments(list);
      })
      .catch(() => {});
    listLessonMedia(lessonId)
      .then((res) => {
        if (!cancelled) setVideos(res.videos || []);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [lessonId, language]);

  // Poll active background job
  useEffect(() => {
    if (!job || !ACTIVE_STATUSES.has(job.status)) return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await getVideoJob(job.id);
        setJob(updated);
        if (updated.status === "completed") {
          const media = await listLessonMedia(lessonId);
          setVideos(media.videos || []);
          setActiveVideoIdx(0);
          addToast("success", "AI Teacher video generated successfully!");
        }
      } catch {
        // Transient poll error; keep polling safely
      }
    }, 2000);
    return () => window.clearInterval(timer);
  }, [job, lessonId, addToast]);

  // Load authenticated Blob URLs for active MP4 & WebVTT captions
  useEffect(() => {
    const active = videos[activeVideoIdx];
    if (!active) return;
    let cancelled = false;
    let createdVideo: string | null = null;
    let createdCaps: string | null = null;

    fetchAuthenticatedMediaBlobUrl(`/api/v1/teaching/media/video/${active.id}`)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        createdVideo = url;
        setVideoUrl(url);
      })
      .catch(() => setVideoUrl(null));

    if (active.has_captions) {
      fetchAuthenticatedMediaBlobUrl(`/api/v1/teaching/media/video/${active.id}/captions`)
        .then((url) => {
          if (cancelled) {
            URL.revokeObjectURL(url);
            return;
          }
          createdCaps = url;
          setCaptionsUrl(url);
        })
        .catch(() => setCaptionsUrl(null));
    }

    return () => {
      cancelled = true;
      if (createdVideo) URL.revokeObjectURL(createdVideo);
      if (createdCaps) URL.revokeObjectURL(createdCaps);
    };
  }, [videos, activeVideoIdx]);

  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.playbackRate = playbackSpeed;
    }
  }, [playbackSpeed, videoUrl]);

  async function handleBuildScript() {
    setBuildingScript(true);
    try {
      const built = await buildLessonScript(lessonId);
      setSegments(built);
      addToast("success", `Structured teaching script ready (${built.length} segments).`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to build script.");
    } finally {
      setBuildingScript(false);
    }
  }

  async function handleGenerateMedia() {
    setStartingJob(true);
    try {
      const created = await createVideoJob({
        lesson_id: lessonId,
        voice_id: voiceId,
        avatar_id: avatarId,
        language,
      });
      setJob(created);
      addToast(
        "info",
        created.is_duplicate
          ? "Resumed existing active generation job."
          : "Video generation job queued."
      );
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to start video job.");
    } finally {
      setStartingJob(false);
    }
  }

  async function handleCancelJob() {
    if (!job) return;
    try {
      const updated = await cancelVideoJob(job.id);
      setJob(updated);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Cancel failed.");
    }
  }

  async function handleRetryFailed() {
    if (!job) return;
    try {
      const updated = await retryFailedVideoJob(job.id);
      setJob(updated);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Retry failed.");
    }
  }

  const ttsBadgeClass =
    ttsStatus?.status === "READY"
      ? "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300"
      : "bg-warning-100 text-warning-700 dark:bg-warning-950 dark:text-warning-300";

  return (
    <section className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-8 space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-surface-200 dark:border-surface-800 pb-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-accent-600 dark:text-accent-400">
            Video Lesson Studio
          </p>
          <h3 className="text-xl font-bold text-surface-900 dark:text-white mt-1">
            Narrated Video Lesson &amp; Animated Teacher
          </h3>
          <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
            Generate natural voice-based video explanations on demand with synchronized captions.
          </p>
        </div>
        {ttsStatus && (
          <span className={`px-3 py-1 rounded-full text-[11px] font-semibold ${ttsBadgeClass}`}>
            {ttsStatus.status === "READY" ? "Voice Narration Ready" : "Voice Narration Unavailable"}
          </span>
        )}
      </div>

      {ttsStatus && ttsStatus.status !== "READY" && (
        <div className="p-3.5 rounded-xl bg-warning-50 dark:bg-warning-950/40 border border-warning-200 dark:border-warning-700/40 text-xs text-warning-800 dark:text-warning-200">
          Voice narration is temporarily unavailable. You can still build and preview the structured teaching script and visual lesson preview below.
        </div>
      )}

      {/* Voice + Avatar Config */}
      <div className="flex flex-col md:flex-row gap-4 items-start md:items-center">
        <LiveSvgAvatarPreview
          avatarId={avatarId}
          expression={segments[0]?.avatar_expression || "happy"}
        />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 flex-1 w-full">
          <div>
            <label
              htmlFor="teacher-voice"
              className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1"
            >
              Teacher Voice
            </label>
            <select
              id="teacher-voice"
              value={voiceId}
              onChange={(e) => setVoiceId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
            >
              {voices.map((v) => (
                <option key={v.voice_id} value={v.voice_id}>
                  {v.display_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="teacher-avatar"
              className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1"
            >
              Animated Teacher
            </label>
            <select
              id="teacher-avatar"
              value={avatarId}
              onChange={(e) => setAvatarId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
            >
              {avatars.length > 0 ? (
                avatars.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.display_name}
                  </option>
                ))
              ) : (
                <>
                  <option value="ananya_2d">Ananya (Mentor)</option>
                  <option value="arjun_2d">Arjun (Presenter)</option>
                </>
              )}
            </select>
          </div>
        </div>
      </div>

      {/* Explicit Action Buttons */}
      <div className="flex flex-wrap gap-3">
        <Button
          variant="outline"
          isLoading={buildingScript}
          onClick={handleBuildScript}
        >
          Build Teaching Script &amp; Segments
        </Button>
        <Button
          variant="primary"
          isLoading={startingJob}
          disabled={Boolean(job && ACTIVE_STATUSES.has(job.status))}
          onClick={handleGenerateMedia}
        >
          Generate Audio &amp; Video
        </Button>
        {job && ACTIVE_STATUSES.has(job.status) && (
          <Button variant="ghost" onClick={handleCancelJob}>
            Cancel Job
          </Button>
        )}
        {job && job.status === "failed" && (
          <Button variant="secondary" onClick={handleRetryFailed}>
            Retry Failed Segments
          </Button>
        )}
      </div>

      {/* Background Job Progress */}
      {job && (
        <div className="p-4 rounded-2xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950 space-y-2">
          <div className="flex items-center justify-between text-xs font-semibold">
            <span>
              Stage: {job.current_stage} ({job.status})
            </span>
            <span>{job.progress_pct}%</span>
          </div>
          <div className="w-full h-2.5 rounded-full bg-surface-200 dark:bg-surface-800 overflow-hidden">
            <div
              className={`h-full transition-all ${
                job.status === "failed"
                  ? "bg-danger-500"
                  : job.status === "completed"
                  ? "bg-accent-500"
                  : "bg-primary-600"
              }`}
              style={{ width: `${job.progress_pct}%` }}
            />
          </div>
          {job.error_message && (
            <p className="text-xs text-danger-600 dark:text-danger-400 pt-1">
              {formatMediaMessage(
                job.error_message,
                "Video generation could not be completed right now. Please try again later."
              )}
            </p>
          )}
        </div>
      )}

      {/* Structured Segments Preview */}
      {segments.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-sm font-semibold text-surface-900 dark:text-white">
            Teaching Script Segments ({segments.length})
          </h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-64 overflow-y-auto pr-1">
            {segments.map((seg) => (
              <div
                key={seg.id}
                className="p-3 rounded-xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950 text-xs space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <strong className="truncate">{seg.order_idx + 1}. {seg.title}</strong>
                  <span className="text-surface-400 whitespace-nowrap">
                    Part {seg.part_number} · ~{Math.round(seg.duration_estimate_sec)}s
                  </span>
                </div>
                <p className="text-[11px] text-primary-600 dark:text-primary-400">
                  {seg.visual_type} · {seg.layout_type} · {seg.avatar_expression}/{seg.avatar_gesture}
                </p>
                <p className="text-surface-600 dark:text-surface-400 line-clamp-2">
                  {seg.narration_text}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Video Player */}
      {videos.length > 0 && videoUrl && (
        <div className="space-y-3 pt-4 border-t border-surface-200 dark:border-surface-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-semibold">AI Teacher Video</h4>
            <div className="flex flex-wrap items-center gap-2">
              {videos.length > 1 &&
                videos.map((v, idx) => (
                  <button
                    key={v.id}
                    type="button"
                    onClick={() => setActiveVideoIdx(idx)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold border cursor-pointer ${
                      idx === activeVideoIdx
                        ? "bg-primary-600 text-white border-primary-600"
                        : "border-surface-300 dark:border-surface-700"
                    }`}
                  >
                    Part {v.part_number}/{v.total_parts}
                  </button>
                ))}
              <select
                aria-label="Playback speed"
                value={playbackSpeed}
                onChange={(e) => setPlaybackSpeed(Number(e.target.value))}
                className="px-2 py-1 rounded-lg border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-xs"
              >
                {SPEED_OPTIONS.map((sp) => (
                  <option key={sp} value={sp}>
                    {sp}x
                  </option>
                ))}
              </select>
            </div>
          </div>
          <video
            ref={videoRef}
            src={videoUrl}
            controls
            playsInline
            className="w-full rounded-2xl bg-black aspect-video"
          >
            {captionsUrl && (
              <track
                kind="captions"
                src={captionsUrl}
                srcLang={language}
                label={language.toUpperCase()}
                default
              />
            )}
          </video>
        </div>
      )}
    </section>
  );
}
