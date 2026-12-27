import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";
import { ThemeProvider } from "@/lib/auth/ThemeProvider";
import ThemeToggle from "@/components/ui/ThemeToggle";
import Sidebar, { SIDEBAR_NAV_ITEMS } from "@/components/dashboard/Sidebar";
import { validateStep } from "@/lib/hooks/useOnboarding";
import {
  CLASS_STEPS,
  INITIAL_ONBOARDING_DATA,
  OTHERS_STEPS,
  OnboardingStep,
} from "@/lib/types/onboarding";
import LandingPage from "@/app/page";

vi.mock("@/lib/auth/context", () => ({
  useAuth: () => ({
    user: { id: "u1", name: "Aarav Sharma", email: "aarav@example.com" },
    isAuthenticated: false,
    isLoading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  }),
}));

describe("Phase 1 Theme System", () => {
  const store: Record<string, string> = {};

  beforeEach(() => {
    for (const k of Object.keys(store)) delete store[k];
    vi.spyOn(window.localStorage, "getItem").mockImplementation((k) => store[k] ?? null);
    vi.spyOn(window.localStorage, "setItem").mockImplementation((k, v) => {
      store[k] = v;
    });
    document.documentElement.classList.remove("dark");
    document.documentElement.removeAttribute("data-theme");
  });

  it("defaults to system and cycles through light and dark persisting preference", () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>
    );

    const btn = screen.getByRole("button");
    expect(btn).toHaveAttribute("aria-label", expect.stringContaining("System"));

    fireEvent.click(btn);
    expect(btn).toHaveAttribute("aria-label", expect.stringContaining("Light"));
    expect(store["edumentor_theme"]).toBe("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");

    fireEvent.click(btn);
    expect(btn).toHaveAttribute("aria-label", expect.stringContaining("Dark"));
    expect(store["edumentor_theme"]).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("hydrates without attribute mismatch when OS prefers dark mode", async () => {
    const { renderToString } = await import("react-dom/server");
    const { hydrateRoot } = await import("react-dom/client");
    const { act } = await import("react");

    const origMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("dark"),
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      onchange: null,
      dispatchEvent: vi.fn(),
    }));
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => {});

    try {
      const html = renderToString(
        <ThemeProvider>
          <ThemeToggle />
        </ThemeProvider>
      );
      const container = document.createElement("div");
      container.innerHTML = html;
      document.body.appendChild(container);

      let root: ReturnType<typeof hydrateRoot> | undefined;
      await act(async () => {
        root = hydrateRoot(
          container,
          <ThemeProvider>
            <ThemeToggle />
          </ThemeProvider>
        );
      });

      expect(consoleErr).not.toHaveBeenCalled();
      const btn = container.querySelector("button");
      expect(btn?.getAttribute("title")).toContain("dark");
      expect(document.documentElement.classList.contains("dark")).toBe(true);

      await act(async () => {
        root?.unmount();
      });
      container.remove();
    } finally {
      consoleErr.mockRestore();
      window.matchMedia = origMatchMedia;
    }
  });
});

describe("Phase 1 Sidebar Navigation", () => {
  it("contains exactly the 7 required navigation sections", () => {
    const labels = SIDEBAR_NAV_ITEMS.map((item) => item.label);
    expect(labels).toEqual([
      "Dashboard",
      "Learn",
      "Documents",
      "Teaching Room",
      "Topic Mastery",
      "Assessment",
      "Learning Roadmap",
    ]);

    render(<Sidebar />);
    for (const label of labels) {
      expect(screen.getAllByText(label).length).toBeGreaterThan(0);
    }
  });
});

describe("Phase 1 Onboarding Logic", () => {
  it("defines 4 steps for Class 1–12 and skips curriculum steps for Others", () => {
    expect(CLASS_STEPS).toEqual([
      OnboardingStep.CLASS_SELECTION,
      OnboardingStep.BOARD_SELECTION,
      OnboardingStep.SUBJECT_SELECTION,
      OnboardingStep.STRONG_WEAK_SUBJECTS,
    ]);
    expect(OTHERS_STEPS).toEqual([OnboardingStep.CLASS_SELECTION]);
  });

  it("validates class, board, state board state requirement, and disjoint strong/weak subjects", () => {
    expect(
      validateStep(OnboardingStep.CLASS_SELECTION, INITIAL_ONBOARDING_DATA).isValid
    ).toBe(false);

    expect(
      validateStep(OnboardingStep.CLASS_SELECTION, {
        ...INITIAL_ONBOARDING_DATA,
        educationLevel: "others",
      }).isValid
    ).toBe(true);

    expect(
      validateStep(OnboardingStep.BOARD_SELECTION, {
        ...INITIAL_ONBOARDING_DATA,
        educationLevel: "class_10",
        board: "STATE_BOARD",
        boardRegion: null,
      }).isValid
    ).toBe(false);

    expect(
      validateStep(OnboardingStep.BOARD_SELECTION, {
        ...INITIAL_ONBOARDING_DATA,
        educationLevel: "class_10",
        board: "STATE_BOARD",
        boardRegion: "MH",
      }).isValid
    ).toBe(true);

    expect(
      validateStep(OnboardingStep.STRONG_WEAK_SUBJECTS, {
        ...INITIAL_ONBOARDING_DATA,
        subjects: ["CBSE_10_MATH", "CBSE_10_SCI"],
        strongSubjects: ["CBSE_10_MATH"],
        weakSubjects: ["CBSE_10_MATH"],
      }).isValid
    ).toBe(false);
  });
});

describe("Phase 1 Landing Page", () => {
  it("renders public hero, phase overview, and auth links", () => {
    render(
      <ThemeProvider>
        <LandingPage />
      </ThemeProvider>
    );
    expect(screen.getByText(/Your Curriculum/i)).toBeInTheDocument();
    expect(screen.getByText(/Create Free Account/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Sign In/i).length).toBeGreaterThan(0);
  });
});
