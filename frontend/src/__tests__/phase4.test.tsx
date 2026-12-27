import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import InteractiveCheckpoints from "@/components/teaching/InteractiveCheckpoints";
import MasteryPage from "@/app/(dashboard)/mastery/page";
import AssessmentPage from "@/app/(dashboard)/assessment/page";

vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: vi.fn() }),
}));
vi.mock("@/components/dashboard/Header", () => ({
  default: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

const mockGenerateCheckpoints = vi.fn();
const mockSubmitCheckpointAnswer = vi.fn();
const mockGetStudentProgress = vi.fn();
const mockListStudentMisconceptions = vi.fn();
const mockListAssessments = vi.fn();

vi.mock("@/lib/api/learning", () => ({
  generateCheckpoints: (...a: unknown[]) => mockGenerateCheckpoints(...a),
  listCheckpoints: vi.fn(),
  submitCheckpointAnswer: (...a: unknown[]) => mockSubmitCheckpointAnswer(...a),
  submitRecoveryAnswer: vi.fn(),
  getStudentProgress: () => mockGetStudentProgress(),
  listStudentMisconceptions: () => mockListStudentMisconceptions(),
  listAssessments: () => mockListAssessments(),
  createAssessment: vi.fn(),
  startAssessment: vi.fn(),
  submitAssessment: vi.fn(),
  getAssessmentResults: vi.fn(),
}));

describe("Phase 4 Interactive Learning, Assessment & Mastery UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads checkpoints and displays misconception + adaptive recovery on wrong answer", async () => {
    mockGenerateCheckpoints.mockResolvedValue([
      {
        id: "cp-1",
        lesson_id: "les-1",
        order_idx: 0,
        concept_label: "Percentage",
        question: "What is 20% of 200?",
        question_type: "mcq",
        options_json: ["40", "20"],
        difficulty: "easy",
        max_marks: 1,
        required: true,
      },
    ]);
    mockSubmitCheckpointAnswer.mockResolvedValue({
      response_id: "res-1",
      attempt_number: 1,
      evaluation: {
        score: 0,
        max_score: 1,
        correctness_status: "incorrect",
        feedback: "Let's try a different explanation.",
        correct_explanation: "40",
        missing_concepts: [],
        suggested_next_action: "start_recovery",
        evaluation_method: "deterministic",
      },
      misconception: {
        id: "m-1",
        error_category: "conceptual_misunderstanding",
        description: "Confusing percentage rate with quantity.",
        confidence_score: 0.86,
        confidence_level: "high",
        recommended_strategy: "real_world_analogy",
      },
      recovery: {
        session_id: "rs-1",
        attempt_id: "ra-1",
        attempt_number: 1,
        max_attempts: 3,
        strategy: "real_world_analogy",
        alternative_explanation: "Think of a 20% discount on a Rs 200 item.",
        recovery_question: "How much is the discount?",
        status: "active",
      },
    });

    render(<InteractiveCheckpoints lessonId="les-1" language="en" />);
    fireEvent.click(screen.getByRole("button", { name: /Start Checkpoints/i }));

    await waitFor(() => {
      expect(screen.getByText("What is 20% of 200?")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "20" }));
    fireEvent.click(screen.getByRole("button", { name: /Submit Answer/i }));

    await waitFor(() => {
      expect(screen.getByText(/What Might Be Confusing \(high confidence\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Think of a 20% discount/i)).toBeInTheDocument();
    });
  });

  it("renders Topic Mastery table with transparent reasons and misconception log", async () => {
    mockGetStudentProgress.mockResolvedValue({
      mastery: {
        concepts: [
          {
            concept_label: "Factorization",
            status: "needs_revision",
            reason: "Open high-confidence misconception.",
            accuracy_pct: 40,
            graded_attempts: 2,
            distinct_sources: 1,
            open_misconceptions: 1,
            recovery_sessions: 1,
          },
        ],
        summary_counts: { needs_revision: 1 },
        total_events: 2,
        total_misconceptions: 1,
        total_recovery_sessions: 1,
        revision_recommendations: [],
        note: "Model weights are NOT retrained.",
      },
      recovery_history: [],
    });
    mockListStudentMisconceptions.mockResolvedValue([
      {
        id: "m-1",
        concept_label: "Factorization",
        error_category: "incorrect_formula_application",
        description: "Sign error during splitting middle term.",
        confidence_score: 0.72,
        confidence_level: "medium",
        recommended_strategy: "step_by_step",
        resolved: false,
      },
    ]);

    render(<MasteryPage />);
    await waitFor(() => {
      expect(screen.getByText("Factorization")).toBeInTheDocument();
      expect(screen.getByText("needs revision")).toBeInTheDocument();
      expect(
        screen.getByText(/Mastery updates automatically from your checkpoint answers/i)
      ).toBeInTheDocument();
      expect(screen.queryByText(/Model weights/i)).not.toBeInTheDocument();
    });
  });

  it("renders Assessment page showing locked state honestly", async () => {
    mockListAssessments.mockResolvedValue([
      {
        id: "a-1",
        topic: "Percentage",
        assessment_type: "final_topic",
        difficulty: "medium",
        learning_mode: "basic_overview",
        language: "en",
        total_marks: 5,
        unlocked: false,
        unlock_reason: "Complete the lesson first to unlock this assessment.",
        status: "locked",
      },
    ]);

    render(<AssessmentPage />);
    await waitFor(() => {
      expect(screen.getByText("Percentage")).toBeInTheDocument();
      expect(screen.getByText(/Complete the lesson first/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Start" })).toBeDisabled();
    });
  });
});
