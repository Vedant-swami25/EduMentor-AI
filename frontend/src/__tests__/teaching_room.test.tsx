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

describe("Phase 2 Teaching Room UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetDocumentStructure.mockResolvedValue([]);
    mockListLessonMessages.mockResolvedValue([]);
    mockSendLessonMessage.mockResolvedValue({ success: false, data: {}, error_code: "PROVIDER_ACCESS_DENIED" });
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

  it("shows Exam Details input only in For Exam mode and generates a topic lesson", async () => {
    mockGenerateTopicLesson.mockResolvedValue({
      success: true,
      grounded: false,
      providers_used: ["nvidia:nvidia/nemotron-3-ultra-550b-a55b"],
      data: {
        lesson_id: "lesson-1",
        lesson: {
          lesson_title: "Photosynthesis Overview",
          learning_objectives: ["Explain light energy conversion"],
          prerequisite_knowledge: ["Plant cells"],
          introduction: "Plants synthesize food using sunlight.",
          main_concepts: [{ title: "Chlorophyll", explanation: "Absorbs light." }],
          step_by_step_explanations: [{ step_number: 1, heading: "Capture", detail: "Sunlight enters leaf." }],
          examples: ["Green leaves"],
          real_world_applications: ["Agriculture"],
          common_mistakes: ["Confusing respiration with photosynthesis"],
          knowledge_check_questions: [{ question: "What pigment absorbs light?", options: ["Chlorophyll"], answer_hint: "Green" }],
          summary: ["Light energy turns into glucose."],
          suggested_next_topic: "Cellular Respiration",
        },
        sources: [],
      },
    });

    render(<TeachingRoomPage />);

    // Switch to Option B: Learn a Topic
    fireEvent.click(screen.getByText("Learn a Topic"));
    expect(screen.queryByLabelText(/Exam Details/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByText("For Exam"));
    expect(screen.getByLabelText(/Exam Details/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Hinglish"));
    fireEvent.change(screen.getByLabelText(/What topic do you want to learn/i), {
      target: { value: "Photosynthesis" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Generate Personalized Lesson/i }));

    await waitFor(() => {
      expect(screen.getByText("Photosynthesis Overview")).toBeInTheDocument();
      expect(screen.getByText("Suggested Next Topic:")).toBeInTheDocument();
    });

    expect(mockGenerateTopicLesson).toHaveBeenCalledWith(
      expect.objectContaining({
        topic: "Photosynthesis",
        mode: "for_exam",
        language: "hinglish",
        answer_source: "general_knowledge",
      })
    );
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
