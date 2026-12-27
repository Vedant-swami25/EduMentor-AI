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
const mockGetLessonSegments = vi.fn();
const mockListLessonMedia = vi.fn();
const mockBuildLessonScript = vi.fn();
const mockCreateVideoJob = vi.fn();

vi.mock("@/lib/api/media", () => ({
  getTTSStatus: () => mockGetTTSStatus(),
  getTTSVoices: (...args: unknown[]) => mockGetTTSVoices(...args),
  listAvatarConfigs: () => mockListAvatarConfigs(),
  getLessonSegments: (...args: unknown[]) => mockGetLessonSegments(...args),
  listLessonMedia: (...args: unknown[]) => mockListLessonMedia(...args),
  buildLessonScript: (...args: unknown[]) => mockBuildLessonScript(...args),
  createVideoJob: (...args: unknown[]) => mockCreateVideoJob(...args),
  getVideoJob: vi.fn(),
  cancelVideoJob: vi.fn(),
  retryFailedVideoJob: vi.fn(),
  fetchAuthenticatedMediaBlobUrl: vi.fn(),
}));

describe("Phase 3 MediaTeacherPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetTTSStatus.mockResolvedValue({
      provider: "gemini_tts",
      status: "NOT_CONFIGURED",
      configured: false,
      enabled: true,
      primary_model: "gemini-3.8-flash-tts",
      fallback_model: "gemini-3.8-flash-lite-tts",
      free_tier_only: true,
      free_tier_confirmed: false,
      auto_paid_fallback: false,
      limits: { max_rpm: 5, max_rpd: 50, max_segment_chars: 1200 },
    });
    mockGetTTSVoices.mockResolvedValue([
      { voice_id: "Kore", display_name: "Kore — Warm Teacher", tone: "Warm", style_hint: "", recommended_languages: ["en", "hi"], gender_hint: "female" },
    ]);
    mockListAvatarConfigs.mockResolvedValue([
      { id: "ananya_2d", display_name: "Ananya (2D Mentor)", engine_type: "2d_vector", description: "", recommended_voice_id: "Kore", style_json: {}, is_active: true },
    ]);
    mockGetLessonSegments.mockResolvedValue([]);
    mockListLessonMedia.mockResolvedValue({ videos: [] });
  });

  it("displays student-friendly voice status without provider names and does NOT auto-generate", async () => {
    render(<MediaTeacherPanel lessonId="lesson-123" language="hi" />);

    await waitFor(() => {
      expect(screen.getByText("Voice Narration Unavailable")).toBeInTheDocument();
      expect(screen.getByText(/Voice narration is temporarily unavailable/i)).toBeInTheDocument();
    });

    const body = document.body.textContent || "";
    for (const forbidden of ["Gemini", "GEMINI_API_KEY", "flash-tts", "Free-Tier", "D:\\EduMentorAI"]) {
      expect(body.toLowerCase()).not.toContain(forbidden.toLowerCase());
    }

    expect(mockCreateVideoJob).not.toHaveBeenCalled();
    expect(mockBuildLessonScript).not.toHaveBeenCalled();
  });

  it("builds script segments and triggers video job only on explicit button clicks", async () => {
    mockBuildLessonScript.mockResolvedValue([
      {
        id: "seg-1",
        lesson_id: "lesson-123",
        order_idx: 0,
        part_number: 1,
        title: "Ohm's Law",
        narration_text: "Welcome to Ohm's Law.",
        caption_text: "Welcome to Ohm's Law.",
        visual_type: "title_slide",
        visual_description: "Title slide",
        layout_type: "teacher_and_diagram",
        avatar_expression: "happy",
        avatar_gesture: "welcoming",
        duration_estimate_sec: 12,
        status: "script_ready",
      },
    ]);
    mockCreateVideoJob.mockResolvedValue({
      id: "job-1",
      lesson_id: "lesson-123",
      status: "queued",
      progress_pct: 5,
      current_stage: "Queued",
      total_segments: 1,
      voice_id: "Kore",
      avatar_id: "ananya_2d",
      language: "en",
      failed_segment_ids_json: [],
      output_video_ids_json: [],
      metrics_json: {},
    });

    render(<MediaTeacherPanel lessonId="lesson-123" language="en" />);

    fireEvent.click(screen.getByRole("button", { name: /Build Teaching Script/i }));
    await waitFor(() => {
      expect(screen.getByText(/Teaching Script Segments \(1\)/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Generate Audio & Video/i }));
    await waitFor(() => {
      expect(mockCreateVideoJob).toHaveBeenCalledWith({
        lesson_id: "lesson-123",
        voice_id: "Kore",
        avatar_id: "ananya_2d",
        language: "en",
      });
      expect(screen.getByText(/Stage: Queued/i)).toBeInTheDocument();
    });
  });
});
