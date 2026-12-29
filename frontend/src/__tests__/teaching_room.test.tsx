import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import TeachingRoomPage from "@/app/(dashboard)/teaching-room/page";

const mockAddToast = vi.fn();

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));

vi.mock("@/components/dashboard/Header", () => ({
  default: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

const mockGetProvidersStatus = vi.fn();
const mockListTeachingDocuments = vi.fn();
const mockGetDocumentStructure = vi.fn();
const mockGenerateTopicLesson = vi.fn();
const mockListLessonMessages = vi.fn();
const mockSendLessonMessage = vi.fn();

vi.mock("@/lib/api/teaching", () => ({
  getProvidersStatus: () => mockGetProvidersStatus(),
  listTeachingDocuments: () => mockListTeachingDocuments(),
  uploadTeachingDocument: vi.fn(),
  getDocumentStructure: (...args: unknown[]) => mockGetDocumentStructure(...args),
  retryDocumentProcessing: vi.fn(),
  deleteTeachingDocument: vi.fn(),
  generateTopicLesson: (...args: unknown[]) => mockGenerateTopicLesson(...args),
  askTeachingQuestion: vi.fn(),
  markLessonCompleted: vi.fn(),
  listLessonMessages: (...args: unknown[]) => mockListLessonMessages(...args),
  sendLessonMessage: (...args: unknown[]) => mockSendLessonMessage(...args),
}));

const mockListCheckpoints = vi.fn();
const mockSubmitCheckpointAnswer = vi.fn();
vi.mock("@/lib/api/learning", () => ({
  listCheckpoints: (...args: unknown[]) => mockListCheckpoints(...args),
  submitCheckpointAnswer: (...args: unknown[]) => mockSubmitCheckpointAnswer(...args),
}));

const mockGetStudentProfile = vi.fn();
vi.mock("@/lib/api/learner", () => ({
  getStudentProfile: () => mockGetStudentProfile(),
}));

const mockAutoGenerateTopicVideo = vi.fn();
const mockGetTTSVoices = vi.fn();
const mockListAvatarConfigs = vi.fn();
vi.mock("@/lib/api/media", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api/media")>("@/lib/api/media");
  return {
    filterVoicesForLanguage: actual.filterVoicesForLanguage,
    resolveVoiceSelection: actual.resolveVoiceSelection,
    autoGenerateTopicVideo: (...args: unknown[]) => mockAutoGenerateTopicVideo(...args),
    getTTSStatus: () => Promise.resolve({ status: "READY", configured: true, enabled: true, primary_model: "mithi-v1-edge", device: "cpu", languages: ["en"], voices_count: 1, local_inference: true, limits: { max_segment_chars: 400 } }),
    getTTSVoices: () => mockGetTTSVoices(),
    listAvatarConfigs: () => mockListAvatarConfigs(),
    listLessonMedia: () => Promise.resolve({ videos: [] }),
    createVideoJob: vi.fn(),
    getVideoJob: vi.fn(),
    cancelVideoJob: vi.fn(),
    retryFailedVideoJob: vi.fn(),
    fetchAuthenticatedMediaBlobUrl: vi.fn(),
  };
});

describe("Phase 2 Teaching Room UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetDocumentStructure.mockResolvedValue([]);
    mockListLessonMessages.mockResolvedValue([]);
    mockListCheckpoints.mockResolvedValue([]);
    mockSendLessonMessage.mockResolvedValue({ success: false, data: {}, error_code: "PROVIDER_ACCESS_DENIED" });
    mockGetStudentProfile.mockResolvedValue({
      education_level: "class_5",
      board: "CBSE",
      preferred_language: "en",
    });
    mockGetTTSVoices.mockResolvedValue([
      { voice_id: "charvi", display_name: "Charvi — Warm Teacher", tone: "Warm", style_hint: "", recommended_languages: ["en"], gender_hint: "female" },
    ]);
    mockListAvatarConfigs.mockResolvedValue([
      { id: "ananya_2d", display_name: "Ananya (Mentor)", engine_type: "2d_vector", description: "", recommended_voice_id: "charvi", style_json: {}, is_active: true },
    ]);
    mockGetProvidersStatus.mockResolvedValue({
      primary_brain: "nvidia/nemotron-3-ultra-550b-a55b",
      providers: {
        nvidia: {
          provider: "nvidia",
          model: "nvidia/nemotron-3-ultra-550b-a55b",
          configured: false,
          status: "NOT_CONFIGURED",
        },
        mistral: {
          provider: "mistral",
          model: "mistral-small-latest",
          configured: false,
          status: "NOT_CONFIGURED",
        },
        groq: {
          provider: "groq",
          model: "llama-3.3-70b-versatile",
          configured: false,
          status: "NOT_CONFIGURED",
        },
      },
    });
    mockListTeachingDocuments.mockResolvedValue({ documents: [], total: 0 });
  });

  it("renders Option A/B, 3 modes, 3 languages, and hides internal AI provider names", async () => {
    render(<TeachingRoomPage />);

    expect(screen.getByText("Teaching Room")).toBeInTheDocument();
    expect(screen.getByText("Option A")).toBeInTheDocument();
    expect(screen.getByText("Option B")).toBeInTheDocument();
    expect(screen.getByText("Basic Overview")).toBeInTheDocument();
    expect(screen.getByText("For Exam")).toBeInTheDocument();
    expect(screen.getByText("Topic Mastery")).toBeInTheDocument();
    expect(screen.getByText("English")).toBeInTheDocument();
    expect(screen.getByText("Hindi")).toBeInTheDocument();
    expect(screen.getByText("Hinglish")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/Stored privately in your account/i)).toBeInTheDocument();
    });

    const body = document.body.textContent || "";
    for (const forbidden of [
      "NVIDIA",
      "Nemotron",
      "Mistral",
      "Groq",
      "Gemini",
      "Primary Brain",
      "D:\\EduMentorAI",
      "OCR 4.1",
    ]) {
      expect(body.toLowerCase()).not.toContain(forbidden.toLowerCase());
    }
  });

  it("removes Option C and triggers one-click Start Learning video lesson from Option B", async () => {
    mockGenerateTopicLesson.mockResolvedValue({
      success: true,
      grounded: false,
      providers_used: ["nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b"],
      data: {
        lesson_id: "notes-prob-5",
        lesson: {
          lesson_title: "Probability Notes",
          learning_objectives: ["Understand chance"],
          prerequisite_knowledge: [],
          introduction: "Probability measures chance.",
          simple_explanation: "A coin has two equal sides.",
          detailed_explanation: "Favorable outcomes divided by total outcomes.",
          definitions: ["Probability: chance of an event."],
          formulas: ["P(E) = Favorable / Total"],
          main_concepts: [],
          step_by_step_explanations: [],
          examples: ["Coin toss = 1/2"],
          real_world_applications: ["Weather"],
          common_mistakes: [],
          important_points: ["Ranges from 0 to 1"],
          knowledge_check_questions: [],
          summary: ["Probability is simple."],
          suggested_next_topic: "Statistics",
        },
        sources: [],
      },
    });
    mockAutoGenerateTopicVideo.mockResolvedValue({
      lesson_id: "lesson-prob-5",
      topic: "Probability",
      lesson_title: "Understanding Probability for Class 5",
      language: "en",
      complexity: "simple",
      is_broad_topic: false,
      suggested_subtopics: [],
      estimated_duration_sec: 120,
      segment_count: 5,
      job: {
        id: "job-prob-1",
        lesson_id: "lesson-prob-5",
        status: "planning",
        progress_pct: 5,
        current_stage: "Preparing your lesson",
        total_segments: 5,
        voice_id: "charvi",
        avatar_id: "ananya_2d",
        language: "en",
        failed_segment_ids_json: [],
        output_video_ids_json: [],
        metrics_json: {},
        estimated_total_sec: 95,
        estimated_remaining_sec: 95,
        estimate_source: "historical",
      },
    });

    render(<TeachingRoomPage />);

    // Option C must NOT exist anywhere
    expect(screen.queryByText("Option C")).not.toBeInTheDocument();
    expect(screen.queryByText("Generate Video")).not.toBeInTheDocument();

    // Switch to Option B: Learn a Topic
    fireEvent.click(screen.getByText("Learn a Topic"));

    await waitFor(() => {
      expect((screen.getByLabelText("Class") as HTMLSelectElement).value).toBe("5");
      expect((screen.getByLabelText("Board") as HTMLSelectElement).value).toBe("CBSE");
      expect((screen.getByLabelText("Language") as HTMLSelectElement).value).toBe("en");
    });

    // Zero developer controls or manual checkpoint buttons visible
    const body = document.body.textContent || "";
    for (const forbidden of [
      "Build Teaching Script",
      "Teaching Script Segments",
      "Generate Audio & Video",
      "Start Checkpoints",
      "Verify Your Understanding",
      "INTERACTIVE CHECKPOINTS",
      "FFmpeg",
      "transcript",
    ]) {
      expect(body.toLowerCase()).not.toContain(forbidden.toLowerCase());
    }

    fireEvent.change(screen.getByLabelText(/What would you like to learn/i), {
      target: { value: "Probability" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Start Learning" }));

    await waitFor(() => {
      expect(mockGenerateTopicLesson).toHaveBeenCalledWith({
        topic: "Probability",
        mode: "basic_overview",
        language: "en",
        answer_source: "general_knowledge",
      });
      expect(mockAutoGenerateTopicVideo).toHaveBeenCalledWith({
        topic: "Probability",
        class_level: 5,
        board: "CBSE",
        subject: null,
        language: "en",
        voice_id: "charvi",
        avatar_id: "female_teacher_01",
      });
      // Notes appear IMMEDIATELY even while video is still generating
      expect(screen.getByText("Notes Ready")).toBeInTheDocument();
      expect(screen.getByText("Probability Notes")).toBeInTheDocument();
      expect(screen.getByText("Preparing your lesson")).toBeInTheDocument();
      expect(screen.getByText(/Estimated time remaining: 01:35/i)).toBeInTheDocument();
    });
  });

  it("preserves ready notes when video fails and retries ONLY video without regenerating notes", async () => {
    mockGenerateTopicLesson.mockResolvedValue({
      success: true,
      grounded: false,
      providers_used: ["nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b"],
      data: {
        lesson_id: "notes-photo-1",
        lesson: {
          lesson_title: "Photosynthesis Study Notes",
          learning_objectives: ["Understand sunlight role"],
          prerequisite_knowledge: [],
          introduction: "Plants make food.",
          simple_explanation: "Sunlight + Water + CO2 make glucose.",
          detailed_explanation: "Occurs inside chloroplasts.",
          definitions: [],
          formulas: [],
          main_concepts: [],
          step_by_step_explanations: [],
          examples: [],
          real_world_applications: [],
          common_mistakes: [],
          important_points: ["Releases oxygen"],
          knowledge_check_questions: [],
          summary: ["Green plants produce food."],
          suggested_next_topic: "Respiration",
        },
        sources: [],
      },
    });
    mockAutoGenerateTopicVideo
      .mockRejectedValueOnce(new Error("Temporary video failure"))
      .mockResolvedValueOnce({
        lesson_id: "vid-photo-2",
        topic: "Photosynthesis",
        lesson_title: "Photosynthesis",
        language: "en",
        complexity: "normal",
        is_broad_topic: false,
        suggested_subtopics: [],
        estimated_duration_sec: 120,
        segment_count: 0,
        job: {
          id: "job-photo-retry",
          lesson_id: "vid-photo-2",
          status: "planning",
          progress_pct: 5,
          current_stage: "Preparing your lesson",
          total_segments: 0,
          voice_id: "charvi",
          avatar_id: "ananya_2d",
          language: "en",
          failed_segment_ids_json: [],
          output_video_ids_json: [],
          metrics_json: {},
          estimated_total_sec: 120,
          estimated_remaining_sec: 120,
          estimate_source: "approximate",
        },
      });

    render(<TeachingRoomPage />);
    fireEvent.click(screen.getByText("Learn a Topic"));
    fireEvent.change(screen.getByLabelText(/What would you like to learn/i), {
      target: { value: "Photosynthesis" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Start Learning" }));

    await waitFor(() => {
      expect(screen.getByText("Notes Ready")).toBeInTheDocument();
      expect(screen.getByText("Photosynthesis Study Notes")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Retry Video" })).toBeInTheDocument();
    });

    expect(mockGenerateTopicLesson).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Retry Video" }));

    await waitFor(() => {
      expect(mockAutoGenerateTopicVideo).toHaveBeenCalledTimes(2);
      // Notes MUST NOT be regenerated when retrying video!
      expect(mockGenerateTopicLesson).toHaveBeenCalledTimes(1);
      expect(screen.getByText("Photosynthesis Study Notes")).toBeInTheDocument();
      expect(screen.getByText(/Estimated time remaining: 02:00/i)).toBeInTheDocument();
    });
  });

  it("shows friendly document status, Learn This Topic, teaching-first sections, and preserves follow-up question on error", async () => {
    mockListTeachingDocuments.mockResolvedValue({
      total: 1,
      documents: [
        {
          id: "doc-1",
          user_id: "user-1",
          stored_file_id: "file-1",
          title: "Percentage Notes",
          mime_type: "text/plain",
          page_count: 2,
          status: "ready",
          ocr_required: false,
          ocr_used: false,
          error_message: null,
          structure_json: {
            chapters: ["Chapter 1: Percentage"],
            topics: ["Percentage Basics"],
            definitions_count: 1,
            formulas_count: 1,
            examples_count: 2,
            tables_count: 1,
          },
          chunk_count: 3,
          embedded_chunk_count: 3,
          is_duplicate: false,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ],
    });
    mockGetDocumentStructure.mockResolvedValue([
      {
        id: "sec-1",
        title: "Percentage Basics",
        level: 2,
        section_type: "topic",
        start_page: 1,
        end_page: 1,
        uncertain: false,
        order_idx: 0,
      },
    ]);
    mockGenerateTopicLesson.mockResolvedValue({
      success: true,
      grounded: true,
      providers_used: ["mistral_embed", "nvidia:nvidia/nemotron-3-ultra-550b-a55b"],
      data: {
        lesson_id: "lesson-doc-1",
        lesson: {
          lesson_title: "Percentage Basics",
          learning_objectives: ["Compute percentages accurately"],
          prerequisite_knowledge: ["Fractions"],
          introduction: "Percentages compare values out of 100.",
          simple_explanation: "Out of 100 equal parts, take the fraction you need.",
          detailed_explanation: "Divide the part by the whole and multiply by 100.",
          definitions: ["Percentage: parts per hundred."],
          formulas: ["Percentage = (Part / Whole) * 100"],
          main_concepts: [{ title: "Base", explanation: "Always use the original whole." }],
          step_by_step_explanations: [],
          examples: ["25/100 = 25%"],
          real_world_applications: ["Discounts"],
          common_mistakes: ["Wrong denominator"],
          important_points: ["100% is the entire whole."],
          knowledge_check_questions: [],
          summary: ["Percent means per hundred."],
          suggested_next_topic: "Profit and Loss",
        },
        sources: [],
      },
    });
    mockSendLessonMessage.mockResolvedValue({
      success: false,
      data: { student_message_id: "msg-1" },
      error_code: "PROVIDER_ACCESS_DENIED",
      error: "[nvidia] Request rejected by provider (HTTP 404).",
    });

    render(<TeachingRoomPage />);

    await waitFor(() => {
      expect(screen.getByText("Ready to Learn")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Inspect" }));

    await waitFor(() => {
      expect(screen.getByText("1 chapter(s)")).toBeInTheDocument();
      expect(screen.getByText("1 definition(s)")).toBeInTheDocument();
      expect(screen.getByText("1 formula(s)")).toBeInTheDocument();
      expect(screen.getByText("Learn This Topic")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Learn This Topic" }));

    await waitFor(() => {
      expect(mockGenerateTopicLesson).toHaveBeenCalledWith(
        expect.objectContaining({
          topic: "Percentage Basics",
          document_id: "doc-1",
        })
      );
      expect(screen.getByText("Simple Explanation")).toBeInTheDocument();
      expect(screen.getByText("Detailed Explanation")).toBeInTheDocument();
      expect(screen.getByText("Important Definitions")).toBeInTheDocument();
      expect(screen.getByText("Key Formulas")).toBeInTheDocument();
      expect(screen.getByText("Important Points to Remember")).toBeInTheDocument();
      expect(screen.getByText(/Ask Your Teacher Anything About This Lesson/i)).toBeInTheDocument();
    });

    const composer = screen.getByPlaceholderText(/Ask a follow-up doubt about this topic/i) as HTMLTextAreaElement;
    fireEvent.change(composer, { target: { value: "Why divide by original value?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/access permissions/i);
      expect(composer.value).toBe("Why divide by original value?");
    });

    const body = document.body.textContent || "";
    for (const forbidden of ["nvidia", "nemotron", "mistral", "groq", "gemini", "404"]) {
      expect(body.toLowerCase()).not.toContain(forbidden);
    }
  });
});
