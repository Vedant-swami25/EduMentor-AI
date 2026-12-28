import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import TextbookLibrary from "@/components/learn/TextbookLibrary";

const mockListTextbooks = vi.fn();
const mockListTextbookSources = vi.fn();
const mockGetTextbookDetail = vi.fn();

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
});
