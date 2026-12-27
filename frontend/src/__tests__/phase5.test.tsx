import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import React from "react";
import RoadmapPage from "@/app/(dashboard)/roadmap/page";

vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: vi.fn() }),
}));
vi.mock("@/components/dashboard/Header", () => ({
  default: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

const mockGetStudentRoadmap = vi.fn();

vi.mock("@/lib/api/intelligence", () => ({
  getStudentRoadmap: () => mockGetStudentRoadmap(),
  refreshStudentRoadmap: vi.fn(),
  getRoadmapNext: vi.fn(),
}));

describe("Phase 5 Learning Roadmap UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders recommended next step, time priority choice, subject progress, and roadmap nodes", async () => {
    mockGetStudentRoadmap.mockResolvedValue({
      roadmap_id: "rm-1",
      version: 2,
      available_minutes_per_day: 45,
      time_plan: {
        scenario: "limited",
        needs_priority_choice: true,
        available_minutes: 45,
        estimated_needed_minutes: 60,
        guidance: "Choose a priority for your 45-minute session.",
        suggested_options: ["exam_prep", "revision", "high_priority", "multi_session"],
      },
      priority_mode: null,
      recommended_next: {
        concept_label: "Percentage",
        subject_code: "MATH",
        chapter_name: "Commercial Math",
        topic_name: "Percentage",
        priority_score: 95,
        reason: "Needs revision and unlocks Profit and Loss.",
        estimated_minutes: 20,
        action: "revise",
      },
      subject_progress: [
        { subject_code: "MATH", total: 3, mastered: 1, needs_revision: 1, in_progress: 0, progress_pct: 33.3 },
      ],
      items: [
        {
          concept_id: "c1",
          concept_label: "Percentage",
          subject_code: "MATH",
          chapter_name: "Commercial Math",
          topic_name: "Percentage",
          category: "needs_revision",
          learning_status: "needs_revision",
          priority_score: 95,
          reason: "Needs revision.",
          estimated_minutes: 20,
          difficulty: "medium",
          locked_by_prerequisites: [],
          postponed: false,
        },
        {
          concept_id: "c2",
          concept_label: "Profit and Loss",
          subject_code: "MATH",
          chapter_name: "Commercial Math",
          topic_name: "Profit and Loss",
          category: "upcoming",
          learning_status: "not_started",
          priority_score: 30,
          reason: "Prerequisite pending.",
          estimated_minutes: 25,
          difficulty: "medium",
          locked_by_prerequisites: ["Percentage"],
          postponed: false,
        },
      ],
      summary_counts: { needs_revision: 1, mastered: 1 },
      note: "Model weights are NOT retrained.",
    });

    render(<RoadmapPage />);

    await waitFor(() => {
      expect(screen.getByText(/Recommended Next Step/i)).toBeInTheDocument();
      expect(screen.getAllByText("Percentage").length).toBeGreaterThan(0);
      expect(screen.getByText("Revise Now")).toBeInTheDocument();
      expect(screen.getByText("Exam Prep")).toBeInTheDocument();
      expect(screen.getByText(/Requires prerequisite\(s\): Percentage/i)).toBeInTheDocument();
      expect(screen.getByText("33.3%")).toBeInTheDocument();
    });
  });
});
