"use client";

/* ============================================
   Edumentor AI — Simple Student Video Lesson Player
   Integrated into document-based lessons with zero developer controls.
   ============================================ */

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import {
  cancelVideoJob,
  createVideoJob,
  fetchAuthenticatedMediaBlobUrl,
  filterVoicesForLanguage,
  getTTSStatus,
  getTTSVoices,
  getVideoJob,
  listAvatarConfigs,
  listLessonMedia,
  resolveVoiceSelection,
  retryFailedVideoJob,
  type AvatarConfig,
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

const SPEED_OPTIONS = [0.75, 1, 1.25, 1.5, 2];
const CAPTIONS_PREF_KEY = "edumentor_captions_enabled";

function friendlyStage(job: MediaJob): string {
  if (job.status === "completed") return "Your video lesson is ready!";
  if (job.status === "cancelled") return "Lesson preparation was cancelled.";
  if (job.status === "failed") return "We couldn't finish creating this video lesson.";
  if (job.status === "queued") return "Preparing your lesson";
  if (job.status === "planning") return "Understanding the topic";
  if (job.status === "script_generation") return "Creating your teacher's explanation";
  if (job.status === "audio_generation") return "Preparing voice narration";
  if (job.status === "avatar_rendering") return "Creating lesson visuals";
  if (job.status === "video_composition") return "Bringing everything together";
  return "Preparing your lesson";
}

function LiveSvgAvatarPreview({ avatarId }: { avatarId: string }) {
  const isArjun = avatarId === "arjun_2d";
  const outfit = isArjun ? "#065F46" : "#1E3A8A";
  const accent = isArjun ? "#34D399" : "#38BDF8";
  const skin = isArjun ? "#E6B48C" : "#F2C6A0";
  const hair = isArjun ? "#1F2937" : "#2B1E19";

  return (
    <svg
      viewBox="0 0 120 120"
      className="w-20 h-20 rounded-2xl border border-surface-200 dark:border-surface-700 bg-primary-50 dark:bg-surface-950 flex-shrink-0"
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
      <path d="M 48 64 Q 60 73 72 64" fill="none" stroke="#9F3A3A" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
}

export default function MediaTeacherPanel({ lessonId, language }: Props) {
  const { addToast } = useToast();
  const videoRef = useRef<HTMLVideoElement>(null);

  const [ttsStatus, setTtsStatus] = useState<TTSStatus | null>(null);
  const [voices, setVoices] = useState<VoiceProfile[]>([]);
  const [avatars, setAvatars] = useState<AvatarConfig[]>([]);
  const [voiceId, setVoiceId] = useState("");
  const [avatarId, setAvatarId] = useState("ananya_2d");
  const voiceManuallyPickedRef = useRef(false);

  const [job, setJob] = useState<MediaJob | null>(null);
  const [startingJob, setStartingJob] = useState(false);
  const [videos, setVideos] = useState<VideoAsset[]>([]);
  const [activeVideoIdx, setActiveVideoIdx] = useState(0);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [captionsUrl, setCaptionsUrl] = useState<string | null>(null);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [captionsEnabled, setCaptionsEnabled] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getTTSStatus()
      .then((res) => {
        if (!cancelled) setTtsStatus(res);
      })
      .catch(() => {});
    getTTSVoices(language)
      .then((list) => {
        if (cancelled) return;
        const compatible = filterVoicesForLanguage(list, language);
        setVoices(compatible);
        setVoiceId((prev) =>
          resolveVoiceSelection(compatible, prev, voiceManuallyPickedRef.current)
        );
      })
      .catch(() => {
        if (!cancelled) {
          setVoices([]);
          setVoiceId("");
        }
      });
    listAvatarConfigs()
      .then((list) => {
        if (!cancelled && list.length > 0) setAvatars(list);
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
          addToast("success", "Your video lesson is ready!");
        }
      } catch {
        // Retry on next poll interval
      }
    }, 2000);
    return () => window.clearInterval(timer);
  }, [job, lessonId, addToast]);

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
    let cancelled = false;
    Promise.resolve().then(() => {
      if (cancelled) return;
      try {
        if (window.localStorage.getItem(CAPTIONS_PREF_KEY) === "true") {
          setCaptionsEnabled(true);
        }
      } catch {
        // ignore storage errors
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.playbackRate = playbackSpeed;
    }
  }, [playbackSpeed, videoUrl]);

  useEffect(() => {
    const vid = videoRef.current;
    if (!vid) return;
    const applyTrackMode = () => {
      for (let i = 0; i < vid.textTracks.length; i += 1) {
        vid.textTracks[i].mode = captionsEnabled ? "showing" : "hidden";
      }
    };
    applyTrackMode();
    vid.addEventListener("loadedmetadata", applyTrackMode);
    return () => {
      vid.removeEventListener("loadedmetadata", applyTrackMode);
    };
  }, [captionsEnabled, captionsUrl, videoUrl]);

  function handleToggleCaptions() {
    setCaptionsEnabled((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(CAPTIONS_PREF_KEY, String(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  }

  async function handleStartVideo() {
    setStartingJob(true);
    try {
      const created = await createVideoJob({
        lesson_id: lessonId,
        voice_id: voiceId || undefined,
        avatar_id: avatarId,
        language,
      });
      setJob(created);
    } catch (err) {
      addToast(
        "error",
        err instanceof Error ? err.message : "Could not start your video lesson."
      );
    } finally {
      setStartingJob(false);
    }
  }

  async function handleCancelJob() {
    if (!job) return;
    try {
      const updated = await cancelVideoJob(job.id);
      setJob(updated);
    } catch {
      addToast("error", "Could not cancel right now.");
    }
  }

  async function handleRetry() {
    if (!job) return;
    try {
      const updated = await retryFailedVideoJob(job.id);
      setJob(updated);
    } catch {
      await handleStartVideo();
    }
  }

  function handleReplay() {
    if (!videoRef.current) return;
    videoRef.current.currentTime = 0;
    videoRef.current.play().catch(() => {});
  }

  function handleDownload() {
    if (!videoUrl) return;
    const a = document.createElement("a");
    a.href = videoUrl;
    a.download = "video-lesson.mp4";
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  const isBusy = Boolean(job && ACTIVE_STATUSES.has(job.status));

  return (
    <section className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-8 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-surface-200 dark:border-surface-800 pb-4">
        <div>
          <h3 className="text-xl font-bold text-surface-900 dark:text-white">
            Video Lesson
          </h3>
          <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
            Watch your animated teacher explain this lesson with voice and captions.
          </p>
        </div>
        {ttsStatus && (
          <span
            className={`px-3 py-1 rounded-full text-[11px] font-semibold ${
              ttsStatus.status === "READY"
                ? "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300"
                : "bg-warning-100 text-warning-700 dark:bg-warning-950 dark:text-warning-300"
            }`}
          >
            {ttsStatus.status === "READY" ? "Voice Ready" : "Voice Unavailable"}
          </span>
        )}
      </div>

      {ttsStatus && ttsStatus.status !== "READY" && (
        <div className="p-3.5 rounded-xl bg-warning-50 dark:bg-warning-950/40 border border-warning-200 dark:border-warning-700/40 text-xs text-warning-800 dark:text-warning-200">
          Voice narration is temporarily unavailable. You can still read your full lesson above.
        </div>
      )}

      <div className="flex flex-col md:flex-row gap-4 items-start md:items-center">
        <LiveSvgAvatarPreview avatarId={avatarId} />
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
              onChange={(e) => {
                voiceManuallyPickedRef.current = true;
                setVoiceId(e.target.value);
              }}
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
              Teacher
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

      <div className="flex flex-wrap gap-3">
        <Button
          variant="primary"
          isLoading={startingJob}
          disabled={isBusy}
          onClick={handleStartVideo}
        >
          Watch Video Lesson
        </Button>
        {isBusy && (
          <Button variant="ghost" onClick={handleCancelJob}>
            Cancel
          </Button>
        )}
        {job && job.status === "failed" && (
          <Button variant="secondary" onClick={handleRetry}>
            Try Again
          </Button>
        )}
      </div>

      {job && (
        <div
          aria-live="polite"
          className="p-4 rounded-2xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950 space-y-2"
        >
          <div className="flex items-center justify-between text-xs font-semibold">
            <span>{friendlyStage(job)}</span>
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
        </div>
      )}

      {videos.length > 0 && videoUrl && (
        <div className="space-y-3 pt-4 border-t border-surface-200 dark:border-surface-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-semibold">Your Video Lesson</h4>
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
              {captionsUrl && (
                <button
                  type="button"
                  onClick={handleToggleCaptions}
                  aria-pressed={captionsEnabled}
                  aria-label={captionsEnabled ? "Turn captions off" : "Turn captions on"}
                  className={`px-2.5 py-1 rounded-lg text-xs font-bold border transition-colors cursor-pointer ${
                    captionsEnabled
                      ? "bg-primary-500 text-surface-950 border-primary-400"
                      : "border-surface-300 dark:border-surface-700 text-surface-600 dark:text-surface-300 hover:border-primary-400"
                  }`}
                >
                  CC
                </button>
              )}
              <Button variant="outline" size="sm" onClick={handleReplay}>
                Replay
              </Button>
              <Button variant="secondary" size="sm" onClick={handleDownload}>
                Download Video
              </Button>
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
              />
            )}
          </video>
        </div>
      )}
    </section>
  );
}
