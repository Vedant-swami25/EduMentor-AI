import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import TeachingRoomPage from "@/app/(dashboard)/teaching-room/page";

const mockAddToast = vi.fn();

vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));

vi.mock("@/components/dashboard/Header", () => ({
  default: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

const mockGetProvidersStatus = vi.fn();
const mockListTeachingDocuments = vi.fn();
const mockGenerateTopicLesson = vi.fn();

vi.mock("@/lib/api/teaching", () => ({
  getProvidersStatus: () => mockGetProvidersStatus(),
  listTeachingDocuments: () => mockListTeachingDocuments(),
  uploadTeachingDocument: vi.fn(),
  getDocumentStructure: vi.fn().mockResolvedValue([]),
  retryDocumentProcessing: vi.fn(),
  deleteTeachingDocument: vi.fn(),
  generateTopicLesson: (...args: unknown[]) => mockGenerateTopicLesson(...args),
  askTeachingQuestion: vi.fn(),
  markLessonCompleted: vi.fn(),
}));

describe("Phase 2 Teaching Room UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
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
});
