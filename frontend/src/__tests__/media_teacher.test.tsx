import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import MediaTeacherPanel from "@/components/teaching/MediaTeacherPanel";

const mockToast = vi.fn();
vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: mockToast }),
}));

const mockGetTTSStatus = vi.fn();
const mockGetTTSVoices = vi.fn();
const mockListAvatarConfigs = vi.fn();
const mockListLessonMedia = vi.fn();
const mockCreateVideoJob = vi.fn();

vi.mock("@/lib/api/media", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api/media")>("@/lib/api/media");
  return {
    filterVoicesForLanguage: actual.filterVoicesForLanguage,
    resolveVoiceSelection: actual.resolveVoiceSelection,
    getTTSStatus: () => mockGetTTSStatus(),
    getTTSVoices: (...args: unknown[]) => mockGetTTSVoices(...args),
    listAvatarConfigs: () => mockListAvatarConfigs(),
    listLessonMedia: (...args: unknown[]) => mockListLessonMedia(...args),
    createVideoJob: (...args: unknown[]) => mockCreateVideoJob(...args),
    getVideoJob: vi.fn(),
    cancelVideoJob: vi.fn(),
    retryFailedVideoJob: vi.fn(),
    fetchAuthenticatedMediaBlobUrl: vi.fn(),
  };
});

describe("Video Lesson Player (Student-Facing)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetTTSStatus.mockResolvedValue({
      provider: "local",
      status: "NOT_CONFIGURED",
      configured: false,
      enabled: true,
      primary_model: "mithi-v1-edge",
      device: "cpu",
      languages: ["en", "hi", "mr"],
      voices_count: 10,
      local_inference: true,
      limits: { max_segment_chars: 400 },
    });
    mockGetTTSVoices.mockResolvedValue([
      { voice_id: "charvi", display_name: "Charvi — Warm Teacher", tone: "Warm", style_hint: "", recommended_languages: ["en", "hi", "mr"], gender_hint: "female" },
    ]);
    mockListAvatarConfigs.mockResolvedValue([
      { id: "ananya_2d", display_name: "Ananya (Mentor)", engine_type: "2d_vector", description: "", recommended_voice_id: "charvi", style_json: {}, is_active: true },
    ]);
    mockListLessonMedia.mockResolvedValue({ videos: [] });
  });

  it("hides developer script/segment controls and internal names", async () => {
    render(<MediaTeacherPanel lessonId="lesson-123" language="hi" />);

    await waitFor(() => {
      expect(screen.getByText("Voice Unavailable")).toBeInTheDocument();
      expect(screen.getByText(/Voice narration is temporarily unavailable/i)).toBeInTheDocument();
    });

    const body = document.body.textContent || "";
    for (const forbidden of [
      "Build Teaching Script",
      "Teaching Script Segments",
      "Generate Audio & Video",
      "Gemini",
      "Mithi",
      "Whisper",
      "FFmpeg",
      "D:\\EduMentorAI",
    ]) {
      expect(body.toLowerCase()).not.toContain(forbidden.toLowerCase());
    }
    expect(mockCreateVideoJob).not.toHaveBeenCalled();
  });

  it("starts video lesson in one click with friendly stage label", async () => {
    mockCreateVideoJob.mockResolvedValue({
      id: "job-1",
      lesson_id: "lesson-123",
      status: "queued",
      progress_pct: 5,
      current_stage: "Preparing your lesson",
      total_segments: 1,
      voice_id: "charvi",
      avatar_id: "ananya_2d",
      language: "en",
      failed_segment_ids_json: [],
      output_video_ids_json: [],
      metrics_json: {},
    });

    render(<MediaTeacherPanel lessonId="lesson-123" language="en" />);
    await waitFor(() => {
      expect(screen.getByRole("combobox", { name: /Teacher Voice/i })).toHaveValue("charvi");
    });
    fireEvent.click(screen.getByRole("button", { name: /Watch Video Lesson/i }));

    await waitFor(() => {
      expect(mockCreateVideoJob).toHaveBeenCalledWith({
        lesson_id: "lesson-123",
        voice_id: "charvi",
        avatar_id: "ananya_2d",
        language: "en",
      });
      expect(screen.getByText("Preparing your lesson")).toBeInTheDocument();
    });
  });
});
