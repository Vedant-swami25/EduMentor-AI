import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import RoadmapPage from "@/app/(dashboard)/roadmap/page";

const mockAddToast = vi.fn();
vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));
vi.mock("@/components/dashboard/Header", () => ({
  default: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

const mockGetStudentProfile = vi.fn();
vi.mock("@/lib/api/learner", () => ({
  getStudentProfile: () => mockGetStudentProfile(),
}));

const mockGenerateStudyPlan = vi.fn();
vi.mock("@/lib/api/intelligence", () => ({
  generateStudyPlan: (...args: unknown[]) => mockGenerateStudyPlan(...args),
}));

describe("Simplified Study Roadmap UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    mockGetStudentProfile.mockResolvedValue({
      education_level: "class_10",
      board: "CBSE",
      subject_details: [
        { code: "CBSE_10_MATH", name: "Mathematics" },
        { code: "CBSE_10_SCI", name: "Science" },
      ],
    });
  });

  it("uses saved profile for Class & Subject mode and displays ONLY the clean day-wise schedule", async () => {
    mockGenerateStudyPlan.mockResolvedValue({
      mode: "class_subject",
      target: "Mathematics",
      level_label: "Class 10",
      board_label: "CBSE",
      title: "Mathematics — 4-Day Study Roadmap",
      difficulty: "medium",
      recommended_days: 10,
      recommended_hours_per_day: 1.5,
      total_expected_hours: 15,
      selected_days: 4,
      selected_hours_per_day: 1.5,
      summary: "Focused plan respecting prerequisites.",
      days: [
        {
          day: 1,
          topic: "Linear Equations",
          subtopics: ["Substitution", "Elimination"],
          goal: "Solve two-variable equations confidently",
          type: "learn",
          tasks: ["Watch the lesson", "Solve 5 guided problems"],
          estimated_minutes: 90,
        },
        {
          day: 2,
          topic: "Quadratic Equations",
          subtopics: ["Factorisation", "Quadratic Formula"],
          goal: "Find roots accurately",
          type: "learn",
          tasks: ["Learn discriminant rules"],
          estimated_minutes: 90,
        },
        {
          day: 3,
          topic: "Revision",
          subtopics: ["Linear", "Quadratic"],
          goal: "Revise key formulas",
          type: "revision",
          tasks: ["Mixed practice set"],
          estimated_minutes: 90,
        },
        {
          day: 4,
          topic: "Assessment Prep",
          subtopics: ["Full Quiz"],
          goal: "Verify exam readiness",
          type: "assessment",
          tasks: ["Timed self-test"],
          estimated_minutes: 90,
        },
      ],
    });

    render(<RoadmapPage />);

    await waitFor(() => {
      expect(screen.getByText(/Uses Class 10 · CBSE/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Mathematics" })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Number of days"), { target: { value: "4" } });
    fireEvent.change(screen.getByLabelText("Daily study hours"), { target: { value: "1.5" } });
    fireEvent.click(screen.getByRole("button", { name: "Generate Roadmap" }));

    await waitFor(() => {
      expect(mockGenerateStudyPlan).toHaveBeenCalledWith({
        mode: "class_subject",
        subject: "Mathematics",
        topic: undefined,
        target_days: 4,
        hours_per_day: 1.5,
      });
      expect(screen.getByText("Mathematics — 4-Day Study Roadmap")).toBeInTheDocument();
      expect(screen.getByText("Linear Equations")).toBeInTheDocument();
      expect(screen.getByText("Quadratic Equations")).toBeInTheDocument();
      expect(screen.getByText(/Study Today/i)).toBeInTheDocument();
      expect(screen.getAllByText(/1 hr 30 min/i).length).toBeGreaterThan(0);
    });

    // Zero old clutter present
    const body = document.body.textContent || "";
    expect(body).not.toContain("Model weights are NOT retrained");
    expect(body).not.toContain("Choose priority:");
    expect(body).not.toContain("All Categories");
  });

  it("supports Specific Topic mode with custom duration", async () => {
    mockGenerateStudyPlan.mockResolvedValue({
      mode: "topic",
      target: "Probability",
      level_label: "Class 10",
      board_label: "CBSE",
      title: "Probability — 3-Day Study Roadmap",
      difficulty: "easy",
      recommended_days: 3,
      recommended_hours_per_day: 1,
      total_expected_hours: 3,
      selected_days: 3,
      selected_hours_per_day: 0.5,
      summary: "Concise topic plan.",
      days: [
        {
          day: 1,
          topic: "Probability Basics",
          subtopics: ["Sample Space"],
          goal: "Understand basic chance",
          type: "learn",
          tasks: ["Learn coin & dice examples"],
          estimated_minutes: 30,
        },
        {
          day: 2,
          topic: "Compound Events",
          subtopics: ["Cards & Marbles"],
          goal: "Apply probability formula",
          type: "practice",
          tasks: ["Practice 8 questions"],
          estimated_minutes: 30,
        },
        {
          day: 3,
          topic: "Probability Test",
          subtopics: ["Review"],
          goal: "Test understanding",
          type: "assessment",
          tasks: ["Take quick quiz"],
          estimated_minutes: 30,
        },
      ],
    });

    render(<RoadmapPage />);
    fireEvent.click(screen.getByText("Specific Topic"));
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "Probability" } });
    fireEvent.change(screen.getByLabelText("Number of days"), { target: { value: "3" } });
    fireEvent.change(screen.getByLabelText("Daily study hours"), { target: { value: "0.5" } });
    fireEvent.click(screen.getByRole("button", { name: "Generate Roadmap" }));

    await waitFor(() => {
      expect(mockGenerateStudyPlan).toHaveBeenCalledWith({
        mode: "topic",
        subject: undefined,
        topic: "Probability",
        target_days: 3,
        hours_per_day: 0.5,
      });
      expect(screen.getByText("Probability — 3-Day Study Roadmap")).toBeInTheDocument();
      expect(screen.getAllByText(/30 min/i).length).toBeGreaterThan(0);
    });
  });
});
