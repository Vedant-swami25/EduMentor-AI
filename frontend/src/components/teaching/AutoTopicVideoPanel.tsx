"use client";

/* ============================================
   Edumentor AI — Learn a Topic
   True Parallel Study Materials Generation:
   - Structured Notes & Video Lesson start SIMULTANEOUSLY on Start Learning
   - Notes appear immediately when ready (even while video is still generating)
   - Dedicated Video Lesson live countdown timer (historical / approximate estimate)
   - Independent status, error handling, retry (retrying video NEVER regenerates notes)
   - Refresh recovery via localStorage + backend job polling
   - Optional WebVTT CC captions (OFF by default) + auto-pause video checkpoints
   Student-friendly language only — zero technical/pipeline details.
   ============================================ */

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import { getStudentProfile } from "@/lib/api/learner";
import {
  listCheckpoints,
  submitCheckpointAnswer,
  type Checkpoint,
} from "@/lib/api/learning";
import {
  autoGenerateTopicVideo,
  cancelVideoJob,
  fetchAuthenticatedMediaBlobUrl,
  filterVoicesForLanguage,
  getTTSVoices,
  getVideoJob,
  listAvatarConfigs,
  listLessonMedia,
  resolveVoiceSelection,
  retryFailedVideoJob,
  type AutoGenerateVideoResponse,
  type AvatarConfig,
  type MediaJob,
  type VideoAsset,
  type VoiceProfile,
} from "@/lib/api/media";
import {
  generateTopicLesson,
  type LanguageCode,
  type StructuredLesson,
} from "@/lib/api/teaching";

interface Props {
  initialTopic?: string;
  onLessonReady?: (lessonId: string, language: LanguageCode, topic: string) => void;
}

type MaterialState = "idle" | "generating" | "ready" | "failed";

const ACTIVE_STATUSES = new Set([
  "queued",
  "planning",
  "script_generation",
  "audio_generation",
  "avatar_rendering",
  "video_composition",
]);

const VIDEO_LANGS = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hindi" },
  { value: "hinglish", label: "Hinglish" },
  { value: "mr", label: "Marathi" },
];

const BOARDS = [
  { value: "CBSE", label: "CBSE" },
  { value: "ICSE", label: "ICSE" },
  { value: "STATE_BOARD", label: "State Board" },
];

const SPEED_OPTIONS = [0.75, 1, 1.25, 1.5, 2];
const LAST_SESSION_KEY = "edumentor_last_topic_video_v1";
const CAPTIONS_PREF_KEY = "edumentor_captions_enabled";

const QUICK_TOPICS = [
  "Probability",
  "Photosynthesis",
  "Newton's Second Law",
  "Quadratic Formula",
  "Water Cycle",
];

function studentStageLabel(job: MediaJob): string {
  if (job.status === "completed") return "Video Ready";
  if (job.status === "cancelled") return "Cancelled";
  if (job.status === "failed") return "We couldn't finish creating this video lesson.";
  if (job.status === "queued") return "Preparing your lesson";
  if (job.status === "planning") return "Preparing your lesson";
  if (job.status === "script_generation") return "Organizing your lesson";
  if (job.status === "audio_generation") return "Preparing voice narration";
  if (job.status === "avatar_rendering") return "Creating lesson visuals";
  if (job.status === "video_composition") return "Bringing everything together";
  return "Preparing your lesson";
}

function parseClassFromProfile(edu?: string | null): string {
  if (!edu) return "";
  const digits = String(edu).replace(/\D+/g, "");
  const n = Number(digits);
  return Number.isInteger(n) && n >= 1 && n <= 12 ? String(n) : "";
}

function formatDurationLabel(sec: number): string {
  const total = Math.max(1, Math.round(sec));
  const mins = Math.floor(total / 60);
  const rem = total % 60;
  return mins > 0 ? `${mins}m ${rem}s` : `${rem}s`;
}

function formatCountdownMMSS(sec: number): string {
  const clamped = Math.max(0, Math.floor(sec));
  const mins = Math.floor(clamped / 60);
  const rem = clamped % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function safeFileSlug(title: string): string {
  return (
    title
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48) || "video-lesson"
  );
}

interface ActiveCheckpointFeedback {
  correctness_status: string;
  feedback: string;
  explanation: string;
}

interface SavedSession {
  topic: string;
  language: string;
  lesson_id?: string | null;
  lesson_title?: string | null;
  notes_lesson_id?: string | null;
  notes?: StructuredLesson | null;
  notes_status?: MaterialState;
  video_job_id?: string | null;
  estimated_total_sec?: number | null;
  estimate_source?: string | null;
  video_started_at?: number | null;
}

export default function AutoTopicVideoPanel({
  initialTopic = "",
  onLessonReady,
}: Props) {
  const { addToast } = useToast();
  const videoRef = useRef<HTMLVideoElement>(null);
  const lastTimeRef = useRef(0);
  const isSeekingRef = useRef(false);

  const [topic, setTopic] = useState(initialTopic);
  const [classLevel, setClassLevel] = useState("");
  const [board, setBoard] = useState("CBSE");
  const [subject, setSubject] = useState("");
  const [language, setLanguage] = useState("en");
  const [voiceId, setVoiceId] = useState("");
  const [avatarId, setAvatarId] = useState("female_teacher_01");
  const voiceManuallyPickedRef = useRef(false);

  const [voices, setVoices] = useState<VoiceProfile[]>([]);
  const [avatars, setAvatars] = useState<AvatarConfig[]>([]);

  const [hasStarted, setHasStarted] = useState(false);
  const [validationErr, setValidationErr] = useState<string | null>(null);

  // Independent NOTES state
  const [notesStatus, setNotesStatus] = useState<MaterialState>("idle");
  const [notes, setNotes] = useState<StructuredLesson | null>(null);
  const [notesLessonId, setNotesLessonId] = useState<string | null>(null);
  const [notesError, setNotesError] = useState<string | null>(null);

  // Independent VIDEO state
  const [videoStatus, setVideoStatus] = useState<MaterialState>("idle");
  const [videoError, setVideoError] = useState<string | null>(null);
  const [result, setResult] = useState<AutoGenerateVideoResponse | null>(null);
  const [job, setJob] = useState<MediaJob | null>(null);
  const [remainingSec, setRemainingSec] = useState<number | null>(null);
  const [elapsedSec, setElapsedSec] = useState<number>(0);
  const [estimateSource, setEstimateSource] = useState<string>("approximate");
  const [videoStartedAt, setVideoStartedAt] = useState<number | null>(null);

  const [videos, setVideos] = useState<VideoAsset[]>([]);
  const [activeIdx, setActiveIdx] = useState(0);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [captionsUrl, setCaptionsUrl] = useState<string | null>(null);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [captionsEnabled, setCaptionsEnabled] = useState(false);

  // Automatic video-synchronized checkpoints
  const [checkpoints, setCheckpoints] = useState<Checkpoint[]>([]);
  const [activeCheckpoint, setActiveCheckpoint] = useState<Checkpoint | null>(null);
  const [selectedAnswer, setSelectedAnswer] = useState("");
  const [checkingAnswer, setCheckingAnswer] = useState(false);
  const [cpFeedback, setCpFeedback] = useState<ActiveCheckpointFeedback | null>(null);
  const [cpError, setCpError] = useState<string | null>(null);

  const persistSession = (patch: Partial<SavedSession>) => {
    try {
      const raw = window.localStorage.getItem(LAST_SESSION_KEY);
      const prev: SavedSession = raw ? (JSON.parse(raw) as SavedSession) : { topic, language };
      window.localStorage.setItem(LAST_SESSION_KEY, JSON.stringify({ ...prev, ...patch }));
    } catch {
      // ignore storage errors safely
    }
  };

  // Auto-fill student profile & restore previous active/completed session on reload
  useEffect(() => {
    let cancelled = false;
    getStudentProfile()
      .then((prof) => {
        if (cancelled || !prof) return;
        const parsedClass = parseClassFromProfile(prof.education_level);
        if (parsedClass) setClassLevel(parsedClass);
        if (prof.board === "CBSE" || prof.board === "ICSE" || prof.board === "STATE_BOARD") {
          setBoard(prof.board);
        }
        if (prof.preferred_language && VIDEO_LANGS.some((l) => l.value === prof.preferred_language)) {
          setLanguage(prof.preferred_language);
        }
      })
      .catch(() => {});

    listAvatarConfigs()
      .then((list) => {
        if (!cancelled && list.length > 0) setAvatars(list);
      })
      .catch(() => {});

    Promise.resolve().then(() => {
      if (cancelled) return;
      try {
        if (window.localStorage.getItem(CAPTIONS_PREF_KEY) === "true") {
          setCaptionsEnabled(true);
        }
        const savedRaw = window.localStorage.getItem(LAST_SESSION_KEY);
        if (!savedRaw) return;
        const saved = JSON.parse(savedRaw) as SavedSession;
        if (saved.topic) setTopic(saved.topic);
        if (saved.notes) {
          setNotes(saved.notes);
          setNotesLessonId(saved.notes_lesson_id || null);
          setNotesStatus("ready");
          setHasStarted(true);
        }
        if (saved.video_job_id) {
          setHasStarted(true);
          setEstimateSource(saved.estimate_source || "approximate");
          setVideoStartedAt(saved.video_started_at || Date.now());
          getVideoJob(saved.video_job_id)
            .then((restoredJob) => {
              if (cancelled) return;
              setJob(restoredJob);
              if (restoredJob.estimated_remaining_sec != null) {
                setRemainingSec(restoredJob.estimated_remaining_sec);
              } else if (saved.estimated_total_sec != null) {
                const elapsed = Math.max(
                  0,
                  Math.floor((Date.now() - (saved.video_started_at || Date.now())) / 1000)
                );
                setRemainingSec(Math.max(0, saved.estimated_total_sec - elapsed));
              }
              setResult({
                lesson_id: restoredJob.lesson_id,
                topic: saved.topic,
                lesson_title: saved.lesson_title || saved.topic,
                language: saved.language || "en",
                complexity: "normal",
                is_broad_topic: false,
                suggested_subtopics: [],
                estimated_duration_sec: restoredJob.estimated_total_sec || saved.estimated_total_sec || 120,
                segment_count: restoredJob.total_segments || 0,
                job: restoredJob,
              });
              if (ACTIVE_STATUSES.has(restoredJob.status)) {
                setVideoStatus("generating");
              } else if (restoredJob.status === "completed") {
                setVideoStatus("ready");
                listLessonMedia(restoredJob.lesson_id)
                  .then((media) => {
                    if (!cancelled && media.videos?.length) setVideos(media.videos);
                  })
                  .catch(() => {});
                listCheckpoints(restoredJob.lesson_id)
                  .then((cps) => {
                    if (!cancelled) setCheckpoints(cps || []);
                  })
                  .catch(() => {});
              } else if (restoredJob.status === "failed") {
                setVideoStatus("failed");
                setVideoError("We couldn't finish creating this video lesson. Your notes are ready above.");
              }
            })
            .catch(() => {});
        } else if (saved.lesson_id) {
          listLessonMedia(saved.lesson_id)
            .then((media) => {
              if (cancelled || !media.videos?.length) return;
              setHasStarted(true);
              setVideos(media.videos);
              setVideoStatus("ready");
              setResult({
                lesson_id: saved.lesson_id!,
                topic: saved.topic,
                lesson_title: saved.lesson_title || saved.topic,
                language: saved.language || "en",
                complexity: "normal",
                is_broad_topic: false,
                suggested_subtopics: [],
                estimated_duration_sec: media.videos[0].duration_sec || 0,
                segment_count: 0,
                job: {
                  id: "restored",
                  lesson_id: saved.lesson_id!,
                  status: "completed",
                  progress_pct: 100,
                  current_stage: "Video Ready",
                  total_segments: 0,
                  voice_id: media.videos[0].voice_id,
                  avatar_id: media.videos[0].avatar_id,
                  language: saved.language || "en",
                  failed_segment_ids_json: [],
                  output_video_ids_json: [],
                  metrics_json: {},
                },
              });
              listCheckpoints(saved.lesson_id!)
                .then((cps) => {
                  if (!cancelled) setCheckpoints(cps || []);
                })
                .catch(() => {});
            })
            .catch(() => {});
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
    let cancelled = false;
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
    return () => {
      cancelled = true;
    };
  }, [language]);

  // Smooth 1-second local countdown + elapsed timer while video is generating
  useEffect(() => {
    if (videoStatus !== "generating") return;
    const tick = window.setInterval(() => {
      setRemainingSec((prev) => (prev != null && prev > 0 ? prev - 1 : 0));
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(tick);
  }, [videoStatus]);

  // Poll real backend video job status independently until complete, failed, or cancelled
  useEffect(() => {
    if (!job || !ACTIVE_STATUSES.has(job.status) || !result) return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await getVideoJob(job.id);
        setJob(updated);
        if (updated.estimated_remaining_sec != null && ACTIVE_STATUSES.has(updated.status)) {
          setRemainingSec(updated.estimated_remaining_sec);
        }
        if (updated.estimate_source) setEstimateSource(updated.estimate_source);

        if (updated.status === "completed") {
          setVideoStatus("ready");
          setRemainingSec(0);
          const [media, cps] = await Promise.all([
            listLessonMedia(result.lesson_id),
            listCheckpoints(result.lesson_id).catch(() => []),
          ]);
          setVideos(media.videos || []);
          setCheckpoints(cps || []);
          setActiveIdx(0);
          lastTimeRef.current = 0;
          persistSession({
            lesson_id: result.lesson_id,
            lesson_title: result.lesson_title,
            video_job_id: updated.id,
          });
          addToast("success", "Your video lesson is ready!");
          const chatLang: LanguageCode =
            result.language === "hi" ||
            result.language === "hinglish" ||
            result.language === "mr"
              ? result.language
              : "en";
          onLessonReady?.(result.lesson_id, chatLang, result.topic);
        } else if (updated.status === "failed") {
          setVideoStatus("failed");
          setVideoError("We couldn't finish creating this video lesson. Your notes remain available above.");
        } else if (updated.status === "cancelled") {
          setVideoStatus("failed");
          setVideoError("Video preparation was cancelled. You can retry anytime without regenerating notes.");
        }
      } catch {
        // Wait calmly for next poll tick without fabricating status
      }
    }, 2000);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job, result, addToast, onLessonReady]);

  // Load authenticated video & separate WebVTT captions blob URLs
  useEffect(() => {
    const active = videos[activeIdx];
    if (!active) return;
    let cancelled = false;
    let vUrl: string | null = null;
    let cUrl: string | null = null;

    fetchAuthenticatedMediaBlobUrl(`/api/v1/teaching/media/video/${active.id}`)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        vUrl = url;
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
          cUrl = url;
          setCaptionsUrl(url);
        })
        .catch(() => setCaptionsUrl(null));
    }

    return () => {
      cancelled = true;
      if (vUrl) URL.revokeObjectURL(vUrl);
      if (cUrl) URL.revokeObjectURL(cUrl);
    };
  }, [videos, activeIdx]);

  useEffect(() => {
    if (videoRef.current) videoRef.current.playbackRate = playbackSpeed;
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
    return () => vid.removeEventListener("loadedmetadata", applyTrackMode);
  }, [captionsEnabled, captionsUrl, videoUrl]);

  function handleToggleCaptions() {
    setCaptionsEnabled((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(CAPTIONS_PREF_KEY, String(next));
      } catch {
        // ignore
      }
      return next;
    });
  }

  // Independent NOTES generator (displays immediately upon completion)
  async function launchNotesGeneration(targetTopic: string, targetLang: string) {
    setNotesStatus("generating");
    setNotesError(null);
    setNotes(null);
    setNotesLessonId(null);

    const notesLang: LanguageCode =
      targetLang === "hi" || targetLang === "hinglish" || targetLang === "mr"
        ? targetLang
        : "en";

    try {
      const res = await generateTopicLesson({
        topic: targetTopic,
        mode: "basic_overview",
        language: notesLang,
        answer_source: "general_knowledge",
      });
      if (!res.success || !res.data.lesson) {
        setNotesStatus("failed");
        setNotesError("We couldn't generate notes for this topic right now. You can retry below.");
        return;
      }
      setNotes(res.data.lesson);
      setNotesLessonId(res.data.lesson_id || null);
      setNotesStatus("ready");
      persistSession({
        topic: targetTopic,
        language: targetLang,
        notes: res.data.lesson,
        notes_lesson_id: res.data.lesson_id || null,
        notes_status: "ready",
      });
      addToast("success", "Your study notes are ready!");
    } catch {
      setNotesStatus("failed");
      setNotesError("We couldn't generate notes for this topic right now. You can retry below.");
    }
  }

  // Independent VIDEO generator (non-blocking 202 + background job + live countdown)
  async function launchVideoGeneration(targetTopic: string, targetLang: string) {
    const startedMs = Date.now();
    setVideoStatus("generating");
    setVideoError(null);
    setVideos([]);
    setVideoUrl(null);
    setCaptionsUrl(null);
    setCheckpoints([]);
    setActiveCheckpoint(null);
    setSelectedAnswer("");
    setCpFeedback(null);
    setCpError(null);
    setVideoStartedAt(startedMs);
    setElapsedSec(0);
    lastTimeRef.current = 0;

    try {
      const res = await autoGenerateTopicVideo({
        topic: targetTopic,
        class_level: classLevel ? Number(classLevel) : null,
        board,
        subject: subject.trim() || null,
        language: targetLang,
        voice_id: voiceId || undefined,
        avatar_id: avatarId,
      });
      setResult(res);
      setJob(res.job);
      const estTotal = res.job.estimated_total_sec ?? Math.round(res.estimated_duration_sec || 120);
      setRemainingSec(res.job.estimated_remaining_sec ?? estTotal);
      setEstimateSource(res.job.estimate_source || "approximate");
      persistSession({
        topic: targetTopic,
        language: targetLang,
        lesson_id: res.lesson_id,
        lesson_title: res.lesson_title,
        video_job_id: res.job.id,
        estimated_total_sec: estTotal,
        estimate_source: res.job.estimate_source || "approximate",
        video_started_at: startedMs,
      });
    } catch {
      setVideoStatus("failed");
      setVideoError("We couldn't start your video lesson right now. Your notes remain safe above.");
    }
  }

  // Single button starts BOTH notes & video truly in parallel
  function handleStartLearning(overrideTopic?: string) {
    const targetTopic = (overrideTopic ?? topic).trim();
    if (targetTopic.length < 2) {
      setValidationErr("Please enter the topic you want to learn.");
      return;
    }
    if (overrideTopic) setTopic(overrideTopic);
    setValidationErr(null);
    setHasStarted(true);
    setRemainingSec(null);

    // Fire simultaneously — neither waits for the other
    void launchNotesGeneration(targetTopic, language);
    void launchVideoGeneration(targetTopic, language);
  }

  async function handleCancelVideo() {
    if (!job) return;
    try {
      const updated = await cancelVideoJob(job.id);
      setJob(updated);
      setVideoStatus("failed");
      setVideoError("Video preparation was cancelled. Your notes remain available above.");
    } catch {
      addToast("error", "Could not cancel right now.");
    }
  }

  // Retries ONLY video without regenerating existing notes
  async function handleRetryVideoOnly() {
    if (job && job.status === "failed" && job.id !== "restored") {
      setVideoStatus("generating");
      setVideoError(null);
      try {
        const updated = await retryFailedVideoJob(job.id);
        setJob(updated);
        setRemainingSec(updated.estimated_remaining_sec ?? updated.estimated_total_sec ?? 120);
        setEstimateSource(updated.estimate_source || "approximate");
        return;
      } catch {
        // Fallback to starting a fresh video-only job (still never regenerates notes)
      }
    }
    const targetTopic = topic.trim();
    if (targetTopic.length >= 2) {
      void launchVideoGeneration(targetTopic, language);
    }
  }

  function handleReplay() {
    if (!videoRef.current) return;
    setActiveCheckpoint(null);
    setCpFeedback(null);
    setSelectedAnswer("");
    lastTimeRef.current = 0;
    videoRef.current.currentTime = 0;
    videoRef.current.play().catch(() => {});
  }

  function handleDownload() {
    if (!videoUrl) return;
    const active = videos[activeIdx];
    const partSuffix = active && active.total_parts > 1 ? `-part-${active.part_number}` : "";
    const a = document.createElement("a");
    a.href = videoUrl;
    a.download = `${safeFileSlug(result?.lesson_title || topic)}${partSuffix}.mp4`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function handleVideoTimeUpdate() {
    const vid = videoRef.current;
    if (!vid || activeCheckpoint || isSeekingRef.current) return;
    const cur = vid.currentTime;
    const prev = lastTimeRef.current;
    lastTimeRef.current = cur;
    if (Math.abs(cur - prev) > 2.5 || cur <= prev) return;

    const hit = checkpoints.find(
      (cp) =>
        !cp.answered &&
        cp.timestamp_sec != null &&
        prev < cp.timestamp_sec &&
        cur >= cp.timestamp_sec
    );
    if (hit) {
      vid.pause();
      setActiveCheckpoint(hit);
      setSelectedAnswer("");
      setCpFeedback(null);
      setCpError(null);
    }
  }

  function handleVideoSeeking() {
    isSeekingRef.current = true;
  }

  function handleVideoSeeked() {
    if (videoRef.current) lastTimeRef.current = videoRef.current.currentTime;
    isSeekingRef.current = false;
  }

  async function handleSubmitCheckpoint() {
    if (!activeCheckpoint || !selectedAnswer.trim()) {
      setCpError("Please choose an answer first.");
      return;
    }
    setCheckingAnswer(true);
    setCpError(null);
    try {
      const res = await submitCheckpointAnswer({
        checkpoint_id: activeCheckpoint.id,
        answer_text: selectedAnswer,
        language,
        prevent_duplicate: true,
      });
      const fb: ActiveCheckpointFeedback = {
        correctness_status: res.evaluation.correctness_status,
        feedback: res.evaluation.feedback,
        explanation: res.evaluation.correct_explanation || res.evaluation.feedback,
      };
      setCpFeedback(fb);
      setCheckpoints((prev) =>
        prev.map((c) =>
          c.id === activeCheckpoint.id
            ? {
                ...c,
                answered: true,
                latest_answer: selectedAnswer,
                correctness_status: fb.correctness_status,
                feedback: fb.feedback,
                correct_explanation: fb.explanation,
              }
            : c
        )
      );
    } catch (err) {
      setCpError(
        err instanceof Error
          ? err.message
          : "Could not check your answer right now. Please try again."
      );
    } finally {
      setCheckingAnswer(false);
    }
  }

  function handleResumeVideo() {
    const resumeAt = activeCheckpoint?.timestamp_sec ?? videoRef.current?.currentTime ?? 0;
    setActiveCheckpoint(null);
    setSelectedAnswer("");
    setCpFeedback(null);
    setCpError(null);
    if (videoRef.current) {
      lastTimeRef.current = Math.max(resumeAt + 0.05, videoRef.current.currentTime);
      videoRef.current.play().catch(() => {});
    }
  }

  const isVideoBusy = videoStatus === "generating";
  const isNotesBusy = notesStatus === "generating";
  const answeredCount = checkpoints.filter((c) => c.answered).length;
  void videoStartedAt;

  return (
    <section className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-8 space-y-6">
      <div className="space-y-1 border-b border-surface-200 dark:border-surface-800 pb-4">
        <h2 className="text-2xl font-bold text-surface-900 dark:text-white">
          Learn a Topic
        </h2>
        <p className="text-sm text-surface-500 dark:text-surface-400">
          Enter a topic and press Start Learning. Your structured notes and narrated video lesson prepare at the same time — read your notes as soon as they&apos;re ready.
        </p>
      </div>

      {/* Topic Input */}
      <div className="space-y-3">
        <Input
          id="learn-topic-input"
          label="What would you like to learn?"
          placeholder="e.g., Probability, Photosynthesis, Water Cycle…"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
        />
        <div className="flex flex-wrap gap-2">
          {QUICK_TOPICS.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => setTopic(ex)}
              className="px-3 py-1 rounded-full text-xs border border-surface-200 dark:border-surface-700 text-surface-600 dark:text-surface-300 hover:border-primary-400 cursor-pointer"
            >
              {ex}
            </button>
          ))}
        </div>
      </div>

      {/* Student Profile Preferences (auto-filled, editable) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        <div>
          <label htmlFor="lt-class" className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1">
            Class
          </label>
          <select
            id="lt-class"
            value={classLevel}
            onChange={(e) => setClassLevel(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
          >
            <option value="">General Level</option>
            {Array.from({ length: 12 }, (_, i) => i + 1).map((c) => (
              <option key={c} value={String(c)}>
                Class {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="lt-board" className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1">
            Board
          </label>
          <select
            id="lt-board"
            value={board}
            onChange={(e) => setBoard(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
          >
            {BOARDS.map((b) => (
              <option key={b.value} value={b.value}>
                {b.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="lt-subject" className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1">
            Subject (optional)
          </label>
          <input
            id="lt-subject"
            type="text"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="e.g., Mathematics, Science"
            className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
          />
        </div>

        <div>
          <label htmlFor="lt-lang" className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1">
            Language
          </label>
          <select
            id="lt-lang"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm"
          >
            {VIDEO_LANGS.map((l) => (
              <option key={l.value} value={l.value}>
                {l.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="lt-voice" className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1">
            Teacher Voice
          </label>
          <select
            id="lt-voice"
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
          <label htmlFor="lt-avatar" className="block text-xs font-semibold text-surface-600 dark:text-surface-300 mb-1">
            Teacher
          </label>
          <select
            id="lt-avatar"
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
                <option value="female_teacher_01">Ananya (Mentor)</option>
                <option value="male_teacher_01">Arjun (Presenter)</option>
              </>
            )}
          </select>
        </div>
      </div>

      {/* Primary Action */}
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="primary"
          size="lg"
          disabled={isNotesBusy || isVideoBusy}
          onClick={() => handleStartLearning()}
        >
          Start Learning
        </Button>
        {isVideoBusy && (
          <Button variant="ghost" onClick={handleCancelVideo}>
            Cancel Video
          </Button>
        )}
      </div>

      {validationErr && (
        <div
          role="alert"
          className="p-4 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400"
        >
          {validationErr}
        </div>
      )}

      {/* ─── STUDY MATERIALS (Parallel Independent Cards) ─── */}
      {hasStarted && (
        <div className="space-y-6 pt-4 border-t border-surface-200 dark:border-surface-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-bold text-surface-900 dark:text-white">
              Study Materials
            </h3>
            <Link
              href="/documents"
              className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline"
            >
              Saved in Documents Library →
            </Link>
          </div>

          {/* ── 1. NOTES CARD (Independent, displays immediately when ready) ── */}
          <div
            aria-live="polite"
            className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-surface-50/70 dark:bg-surface-950/60 p-5 md:p-6 space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-bold uppercase tracking-wider text-surface-500 dark:text-slate-400">
                NOTES
              </p>
              <span
                className={`px-3 py-1 rounded-full text-xs font-semibold ${
                  notesStatus === "ready"
                    ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                    : notesStatus === "failed"
                    ? "bg-danger-50 text-danger-600 dark:bg-danger-950/60 dark:text-danger-400"
                    : "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]"
                }`}
              >
                {notesStatus === "ready"
                  ? "Notes Ready"
                  : notesStatus === "failed"
                  ? "Failed"
                  : notesStatus === "generating"
                  ? "Generating..."
                  : "Pending"}
              </span>
            </div>

            {notesStatus === "generating" && (
              <p className="text-sm text-surface-600 dark:text-slate-300 animate-pulse">
                Preparing your structured notes for <strong>{topic}</strong>…
              </p>
            )}

            {notesStatus === "failed" && (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm text-danger-600 dark:text-danger-400">
                  {notesError || "Could not generate notes right now."}
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void launchNotesGeneration(topic.trim(), language)}
                >
                  Retry Notes
                </Button>
              </div>
            )}

            {notesStatus === "ready" && notes && (
              <div className="space-y-4 text-sm text-surface-800 dark:text-slate-200">
                <h4 className="text-xl font-bold text-surface-900 dark:text-white">
                  {notes.lesson_title}
                </h4>

                {notes.learning_objectives?.length > 0 && (
                  <div className="p-4 rounded-xl bg-white dark:bg-surface-900 border border-surface-200 dark:border-white/[0.06]">
                    <p className="text-xs font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 mb-2">
                      What You Will Learn
                    </p>
                    <ul className="list-disc pl-5 space-y-1">
                      {notes.learning_objectives.map((o, i) => (
                        <li key={i}>{o}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {notes.simple_explanation && (
                  <div className="space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Simple Explanation
                    </p>
                    <p className="leading-relaxed whitespace-pre-wrap">{notes.simple_explanation}</p>
                  </div>
                )}

                {notes.detailed_explanation && (
                  <div className="space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Detailed Explanation
                    </p>
                    <p className="leading-relaxed whitespace-pre-wrap">{notes.detailed_explanation}</p>
                  </div>
                )}

                {(notes.definitions?.length ?? 0) > 0 && (
                  <div className="space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Important Definitions
                    </p>
                    <ul className="list-disc pl-5 space-y-1">
                      {(notes.definitions || []).map((d, i) => (
                        <li key={i}>{d}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {(notes.formulas?.length ?? 0) > 0 && (
                  <div className="p-4 rounded-xl bg-amber-50/70 dark:bg-[#d4af37]/10 border border-amber-200 dark:border-[#d4af37]/30 space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Key Formulas
                    </p>
                    <ul className="list-disc pl-5 space-y-1 font-medium">
                      {(notes.formulas || []).map((f, i) => (
                        <li key={i}>{f}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {notes.main_concepts?.length > 0 && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {notes.main_concepts.map((c, i) => (
                      <div
                        key={i}
                        className="p-3.5 rounded-xl bg-white dark:bg-surface-900 border border-surface-200 dark:border-white/[0.06]"
                      >
                        <p className="font-semibold text-surface-900 dark:text-white">{c.title}</p>
                        <p className="text-xs mt-1 text-surface-600 dark:text-slate-300 leading-relaxed">
                          {c.explanation}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                {notes.examples?.length > 0 && (
                  <div className="space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">Examples</p>
                    <ul className="list-disc pl-5 space-y-1">
                      {notes.examples.map((ex, i) => (
                        <li key={i}>{ex}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {(notes.important_points?.length ?? 0) > 0 && (
                  <div className="space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">
                      Important Points to Remember
                    </p>
                    <ul className="list-disc pl-5 space-y-1">
                      {(notes.important_points || []).map((pt, i) => (
                        <li key={i}>{pt}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {notes.summary?.length > 0 && (
                  <div className="p-4 rounded-xl bg-white dark:bg-surface-900 border border-surface-200 dark:border-white/[0.06] space-y-1">
                    <p className="font-semibold text-surface-900 dark:text-white">Quick Summary</p>
                    <ul className="list-disc pl-5 space-y-1">
                      {notes.summary.map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {notesLessonId && (
                  <p className="text-xs text-surface-500 dark:text-slate-400">
                    Automatically saved to your Documents Library.
                  </p>
                )}
              </div>
            )}
          </div>

          {/* ── 2. VIDEO LESSON CARD (Independent status + live countdown timer) ── */}
          <div
            aria-live="polite"
            className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-surface-50/70 dark:bg-surface-950/60 p-5 md:p-6 space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-bold uppercase tracking-wider text-surface-500 dark:text-slate-400">
                VIDEO LESSON
              </p>
              <span
                className={`px-3 py-1 rounded-full text-xs font-semibold ${
                  videoStatus === "ready"
                    ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                    : videoStatus === "failed"
                    ? "bg-danger-50 text-danger-600 dark:bg-danger-950/60 dark:text-danger-400"
                    : "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]"
                }`}
              >
                {videoStatus === "ready"
                  ? "Video Ready"
                  : videoStatus === "failed"
                  ? "Failed"
                  : videoStatus === "generating"
                  ? "Generating..."
                  : "Pending"}
              </span>
            </div>

            {videoStatus === "generating" && job && (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                  <span className="font-semibold text-surface-900 dark:text-white">
                    {studentStageLabel(job)}
                  </span>
                  <span className="text-primary-600 dark:text-primary-400 text-xs font-semibold">
                    {job.progress_pct}%
                  </span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-surface-200 dark:bg-surface-800 overflow-hidden">
                  <div
                    className="h-full bg-primary-600 transition-all duration-300"
                    style={{ width: `${Math.max(5, job.progress_pct)}%` }}
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-surface-600 dark:text-slate-300">
                  {remainingSec != null && remainingSec > 0 ? (
                    <span className="font-semibold tabular-nums">
                      Estimated time remaining: {formatCountdownMMSS(remainingSec)}{" "}
                      <span className="font-normal text-surface-500 dark:text-slate-400">
                        ({estimateSource === "historical" ? "estimated" : "approximate estimate"})
                      </span>
                    </span>
                  ) : (
                    <span className="font-medium text-amber-700 dark:text-[#f9d976]">
                      Taking a little longer than expected — still preparing your video lesson…
                    </span>
                  )}
                  <span className="tabular-nums text-surface-500 dark:text-slate-400">
                    Elapsed: {formatCountdownMMSS(elapsedSec)}
                  </span>
                </div>
              </div>
            )}

            {videoStatus === "generating" && !job && (
              <p className="text-sm text-surface-600 dark:text-slate-300 animate-pulse">
                Starting your video lesson…
              </p>
            )}

            {videoStatus === "failed" && (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm text-danger-600 dark:text-danger-400">
                  {videoError || "We couldn't finish creating this video lesson."}
                </p>
                <Button variant="secondary" size="sm" onClick={() => void handleRetryVideoOnly()}>
                  Retry Video
                </Button>
              </div>
            )}

            {/* Complete Video Player with Optional CC Toggle & Synchronized Checkpoints */}
            {videoStatus === "ready" && videos.length > 0 && videoUrl && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h4 className="text-base font-bold text-surface-900 dark:text-white">
                      {result?.lesson_title || notes?.lesson_title || topic}
                    </h4>
                    <p className="text-xs text-surface-500 dark:text-slate-400">
                      {formatDurationLabel(videos[activeIdx]?.duration_sec || 0)}
                      {captionsUrl ? (captionsEnabled ? " · Captions On" : " · Captions Off") : ""}
                      {checkpoints.length > 0
                        ? ` · ${answeredCount}/${checkpoints.length} quick question(s) answered`
                        : ""}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {videos.length > 1 &&
                      videos.map((v, idx) => (
                        <button
                          key={v.id}
                          type="button"
                          onClick={() => setActiveIdx(idx)}
                          className={`px-2.5 py-1 rounded-lg text-xs font-semibold border cursor-pointer ${
                            idx === activeIdx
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

                <div className="relative rounded-2xl overflow-hidden bg-black">
                  <video
                    ref={videoRef}
                    src={videoUrl}
                    controls
                    playsInline
                    onTimeUpdate={handleVideoTimeUpdate}
                    onSeeking={handleVideoSeeking}
                    onSeeked={handleVideoSeeked}
                    className="w-full aspect-video"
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

                  {activeCheckpoint && (
                    <div
                      role="dialog"
                      aria-modal="true"
                      aria-label="Quick Check Question"
                      className="absolute inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 md:p-6"
                    >
                      <div className="w-full max-w-lg rounded-2xl border border-primary-400/50 bg-surface-950 p-5 md:p-6 space-y-4 text-white shadow-2xl">
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="font-semibold uppercase tracking-wider text-primary-400">
                            Quick Check · {activeCheckpoint.concept_label}
                          </span>
                          <span className="text-surface-400">
                            Paused @ {formatDurationLabel(activeCheckpoint.timestamp_sec || 0)}
                          </span>
                        </div>

                        <p className="text-base md:text-lg font-semibold leading-snug">
                          {activeCheckpoint.question}
                        </p>

                        {!cpFeedback ? (
                          <>
                            {activeCheckpoint.options_json.length > 0 ? (
                              <div className="grid grid-cols-1 gap-2">
                                {activeCheckpoint.options_json.map((opt) => (
                                  <button
                                    key={opt}
                                    type="button"
                                    onClick={() => setSelectedAnswer(opt)}
                                    className={`w-full px-4 py-2.5 rounded-xl border-2 text-left text-sm transition-all cursor-pointer ${
                                      selectedAnswer === opt
                                        ? "border-primary-400 bg-primary-500/20 text-white"
                                        : "border-surface-700 bg-surface-900/70 text-surface-200 hover:border-primary-500/60"
                                    }`}
                                  >
                                    {opt}
                                  </button>
                                ))}
                              </div>
                            ) : (
                              <input
                                type="text"
                                value={selectedAnswer}
                                onChange={(e) => setSelectedAnswer(e.target.value)}
                                placeholder="Type your answer…"
                                className="w-full px-3.5 py-2.5 rounded-xl border border-surface-700 bg-surface-900 text-sm text-white"
                              />
                            )}
                            {cpError && <p className="text-xs text-danger-400">{cpError}</p>}
                            <div className="flex justify-end">
                              <Button
                                variant="primary"
                                isLoading={checkingAnswer}
                                disabled={!selectedAnswer.trim()}
                                onClick={handleSubmitCheckpoint}
                              >
                                Check Answer
                              </Button>
                            </div>
                          </>
                        ) : (
                          <div className="space-y-4">
                            <div
                              className={`p-4 rounded-xl border text-sm space-y-1.5 ${
                                cpFeedback.correctness_status === "correct"
                                  ? "border-accent-500/60 bg-accent-500/15"
                                  : "border-warning-500/60 bg-warning-500/15"
                              }`}
                            >
                              <p className="font-bold">
                                {cpFeedback.correctness_status === "correct"
                                  ? "Great job! That's correct."
                                  : "Good try! Let's understand it."}
                              </p>
                              <p className="text-surface-200 leading-relaxed">
                                {cpFeedback.explanation}
                              </p>
                            </div>
                            <div className="flex justify-end">
                              <Button variant="primary" onClick={handleResumeVideo}>
                                Continue Watching
                              </Button>
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>

                {checkpoints.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {checkpoints.map((cp, idx) => (
                      <button
                        key={cp.id}
                        type="button"
                        onClick={() => {
                          if (videoRef.current && cp.timestamp_sec != null) {
                            lastTimeRef.current = Math.max(0, cp.timestamp_sec - 0.5);
                            videoRef.current.currentTime = lastTimeRef.current;
                          }
                          if (cp.answered) {
                            setActiveCheckpoint(cp);
                            setCpFeedback({
                              correctness_status: cp.correctness_status || "correct",
                              feedback: cp.feedback || "",
                              explanation: cp.correct_explanation || cp.feedback || "",
                            });
                          } else {
                            setActiveCheckpoint(cp);
                            setSelectedAnswer("");
                            setCpFeedback(null);
                            videoRef.current?.pause();
                          }
                        }}
                        className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors cursor-pointer ${
                          cp.answered
                            ? cp.correctness_status === "correct"
                              ? "border-accent-500/60 bg-accent-500/10 text-accent-700 dark:text-accent-300"
                              : "border-warning-500/60 bg-warning-500/10 text-warning-700 dark:text-warning-300"
                            : "border-surface-300 dark:border-surface-700 text-surface-600 dark:text-surface-300 hover:border-primary-400"
                        }`}
                      >
                        {cp.answered ? "✓ " : "• "}Question {idx + 1} · {formatDurationLabel(cp.timestamp_sec || 0)}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
