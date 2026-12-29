import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import TextbookLibrary from "@/components/learn/TextbookLibrary";
import LearnPage from "@/app/(dashboard)/learn/page";

const mockListTextbooks = vi.fn();
const mockListTextbookSources = vi.fn();
const mockGetTextbookDetail = vi.fn();
const mockGetStudentProfile = vi.fn();

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/learn",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), back: vi.fn() }),
}));

vi.mock("@/components/dashboard/Header", () => ({
  default: ({ title }: { title: string }) => <header>{title}</header>,
}));

vi.mock("@/lib/api/learner", () => ({
  getStudentProfile: (...args: unknown[]) => mockGetStudentProfile(...args),
}));

vi.mock("@/lib/api/textbooks", () => ({
  listTextbooks: (...args: unknown[]) => mockListTextbooks(...args),
  listTextbookSources: (...args: unknown[]) => mockListTextbookSources(...args),
  getTextbookDetail: (...args: unknown[]) => mockGetTextbookDetail(...args),
}));

describe("Textbook Library UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockListTextbookSources.mockResolvedValue([
      {
        id: "s1",
        code: "ncert",
        board_code: "CBSE",
        name: "NCERT Official Textbooks Portal",
        official_url: "https://ncert.nic.in/textbook.php",
        integration_status: "verified",
        copyright_summary: "NCERT copyright",
        redistribution_allowed: false,
        embedding_allowed: false,
        automated_sync_allowed: false,
        is_active: true,
      },
      {
        id: "s2",
        code: "gujarat_gsbstb",
        board_code: "STATE_BOARD",
        state_code: "GJ",
        name: "Gujarat State School Textbook Board",
        official_url: "https://gsbstb.org/",
        integration_status: "registry_only",
        copyright_summary: "Registry only",
        redistribution_allowed: false,
        embedding_allowed: false,
        automated_sync_allowed: false,
        is_active: true,
      },
    ]);
    mockListTextbooks.mockResolvedValue({
      items: [
        {
          id: "b1",
          source_code: "ncert",
          board_code: "CBSE",
          class_level: 10,
          subject_name: "Mathematics",
          medium: "English",
          title: "Mathematics (Class 10)",
          syllabus_year: "2024–25",
          source_name: "NCERT Official Textbooks Portal",
          official_source_url: "https://ncert.nic.in/textbook.php",
          document_url: "https://ncert.nic.in/textbook.php",
          access_type: "official_external_link",
          copyright_status: "Copyright © NCERT — personal study only",
          redistribution_allowed: false,
          embedding_allowed: false,
          download_allowed: false,
          chapter_count: 1,
          availability_status: "link_verified",
        },
        {
          id: "b2",
          source_code: "cisce_publications",
          board_code: "ICSE",
          class_level: 10,
          subject_name: "English",
          medium: "English",
          title: "ICSE Class 10 Prescribed Literature",
          syllabus_year: "2025",
          source_name: "ICSE Official Portal",
          official_source_url: "https://cisce.org/",
          access_type: "publisher_purchase_link",
          copyright_status: "Private publisher textbook",
          redistribution_allowed: false,
          embedding_allowed: false,
          download_allowed: false,
          availability_status: "link_verified",
        },
      ],
      total: 2,
      page: 1,
      page_size: 48,
      available_mediums: ["English", "Hindi"],
      available_years: ["2025", "2024–25"],
    });
    mockGetTextbookDetail.mockResolvedValue({
      id: "b1",
      source_code: "ncert",
      board_code: "CBSE",
      class_level: 10,
      subject_name: "Mathematics",
      medium: "English",
      title: "Mathematics (Class 10)",
      source_name: "NCERT Official Textbooks Portal",
      official_source_url: "https://ncert.nic.in/textbook.php",
      document_url: "https://ncert.nic.in/textbook.php",
      access_type: "official_external_link",
      copyright_status: "Copyright © NCERT — personal study only",
      redistribution_allowed: false,
      embedding_allowed: false,
      download_allowed: false,
      availability_status: "link_verified",
      chapters: [
        {
          id: "c1",
          textbook_id: "b1",
          chapter_number: 1,
          title: "Real Numbers",
          topics_json: ["Prime Factorization"],
          is_sample: true,
        },
      ],
    });
  });

  it("renders textbook cards with adaptive actions, zero unauthorized download buttons, and opens chapter reader", async () => {
    render(<TextbookLibrary defaultBoard="CBSE" defaultClass={10} />);

    await waitFor(() => {
      expect(screen.getByText("Mathematics (Class 10)")).toBeInTheDocument();
      expect(screen.getByText("Open Official Textbook")).toBeInTheDocument();
      expect(screen.getByText("View Publisher Info")).toBeInTheDocument();
      expect(screen.getByText("Registry Only")).toBeInTheDocument();
    });

    // No broken download button or CISCE board label or internal provider names
    expect(screen.queryByRole("link", { name: /Download PDF/i })).not.toBeInTheDocument();
    const text = document.body.textContent || "";
    expect(text).not.toMatch(/\b(NVIDIA|Nemotron|Mistral|Groq|Gemini)\b/i);

    // Open textbook reader modal -> chapter learning modes
    fireEvent.click(screen.getByText("Open Official Textbook"));
    await waitFor(() => {
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(screen.getAllByText("Real Numbers").length).toBeGreaterThanOrEqual(2);
      expect(screen.getByRole("link", { name: /Basic Overview/i })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /For Exam/i })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /Topic Mastery/i })).toBeInTheDocument();
    });
  });

  it("supports filtering across CBSE, ICSE, State Board, and classes 1–12", async () => {
    render(<TextbookLibrary />);

    await waitFor(() => {
      expect(screen.getByLabelText("Filter by board")).toBeInTheDocument();
    });

    const boardSelect = screen.getByLabelText("Filter by board") as HTMLSelectElement;
    const classSelect = screen.getByLabelText("Filter by class") as HTMLSelectElement;

    expect(Array.from(boardSelect.options).map((o) => o.value)).toEqual([
      "",
      "CBSE",
      "ICSE",
      "STATE_BOARD",
    ]);
    expect(Array.from(classSelect.options).length).toBe(13); // All + Classes 1-12

    fireEvent.change(boardSelect, { target: { value: "STATE_BOARD" } });
    fireEvent.change(classSelect, { target: { value: "8" } });

    await waitFor(() => {
      expect(screen.getByLabelText("Filter by state")).toBeInTheDocument();
      expect(mockListTextbooks).toHaveBeenCalledWith(
        expect.objectContaining({
          board: "STATE_BOARD",
          class_level: 8,
        })
      );
    });
  });

  it("Learn page displays only Textbook Library and applies student profile defaults", async () => {
    mockGetStudentProfile.mockResolvedValue({
      education_level: "class_10",
      board: "CBSE",
      board_region: null,
    });

    render(<LearnPage />);

    await waitFor(() => {
      expect(screen.getByText("Textbook Library")).toBeInTheDocument();
      expect(screen.getByText("Mathematics (Class 10)")).toBeInTheDocument();
    });

    // Profile defaults automatically applied to TextbookLibrary query
    expect(mockListTextbooks).toHaveBeenCalledWith(
      expect.objectContaining({
        board: "CBSE",
        class_level: 10,
      })
    );

    // Curriculum Explorer / Library tabs, notices, and drill-down removed
    expect(screen.queryByRole("button", { name: /Curriculum Explorer/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Curriculum Library/i })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Curriculum breadcrumb/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Choose Education Board/i)).not.toBeInTheDocument();
  });

  it("Learn page auto-detects State Board region from student profile", async () => {
    mockGetStudentProfile.mockResolvedValue({
      education_level: "class_9",
      board: "STATE_BOARD",
      board_region: "MH",
    });

    render(<LearnPage />);

    await waitFor(() => {
      expect(mockListTextbooks).toHaveBeenCalledWith(
        expect.objectContaining({
          board: "STATE_BOARD",
          state: "MH",
          class_level: 9,
        })
      );
    });

    const stateSelect = screen.getByLabelText("Filter by state") as HTMLSelectElement;
    expect(stateSelect.value).toBe("MH");
  });
});
