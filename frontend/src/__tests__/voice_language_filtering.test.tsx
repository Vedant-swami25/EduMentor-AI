import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import AutoTopicVideoPanel from "@/components/teaching/AutoTopicVideoPanel";
import type { VoiceProfile } from "@/lib/api/media";

vi.mock("@/components/ui/Toast", () => ({
  useToast: () => ({ addToast: vi.fn() }),
}));

vi.mock("@/lib/api/learner", () => ({
  getStudentProfile: vi.fn().mockResolvedValue({
    education_level: "class_8",
    board: "CBSE",
    preferred_language: "hi",
  }),
}));

vi.mock("@/lib/api/learning", () => ({
  listCheckpoints: vi.fn().mockResolvedValue([]),
  submitCheckpointAnswer: vi.fn(),
}));

vi.mock("@/lib/api/teaching", () => ({
  generateTopicLesson: vi.fn(),
}));

const mockGetTTSVoices = vi.fn();
const mockListAvatarConfigs = vi.fn();

vi.mock("@/lib/api/media", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api/media")>("@/lib/api/media");
  return {
    filterVoicesForLanguage: actual.filterVoicesForLanguage,
    resolveVoiceSelection: actual.resolveVoiceSelection,
    getTTSVoices: (...args: unknown[]) => mockGetTTSVoices(...args),
    listAvatarConfigs: () => mockListAvatarConfigs(),
    autoGenerateTopicVideo: vi.fn(),
    getVideoJob: vi.fn(),
    listLessonMedia: vi.fn().mockResolvedValue({ videos: [] }),
    cancelVideoJob: vi.fn(),
    retryFailedVideoJob: vi.fn(),
    fetchAuthenticatedMediaBlobUrl: vi.fn(),
  };
});

// Deliberately distinct voice sets per language to prove strict dynamic filtering
// and automatic replacement of incompatible selections.
const VOICE_FIXTURES: Record<string, VoiceProfile[]> = {
  hi: [
    { voice_id: "ahana", display_name: "Ahana — Calm Hindi Mentor", tone: "Calm", style_hint: "", recommended_languages: ["hi"], gender_hint: "female", is_default_for_language: true },
    { voice_id: "satvik", display_name: "Satvik — Energetic Explainer", tone: "Clear", style_hint: "", recommended_languages: ["hi"], gender_hint: "male", is_default_for_language: false },
  ],
  mr: [
    { voice_id: "vaidehi", display_name: "Vaidehi — Friendly Tutor", tone: "Gentle", style_hint: "", recommended_languages: ["mr"], gender_hint: "female", is_default_for_language: true },
    { voice_id: "vasant", display_name: "Vasant — Steady Lecturer", tone: "Balanced", style_hint: "", recommended_languages: ["mr"], gender_hint: "male", is_default_for_language: false },
  ],
  en: [
    { voice_id: "charvi", display_name: "Charvi — Warm Teacher", tone: "Warm", style_hint: "", recommended_languages: ["en"], gender_hint: "female", is_default_for_language: true },
    { voice_id: "anirban", display_name: "Anirban — Scholarly Narrator", tone: "Measured", style_hint: "", recommended_languages: ["en"], gender_hint: "male", is_default_for_language: false },
  ],
};

describe("Dynamic Language-Based Teacher Voice Selection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    mockListAvatarConfigs.mockResolvedValue([
      { id: "female_teacher_01", display_name: "Ananya (Mentor)", engine_type: "2d_vector", description: "", recommended_voice_id: "charvi", style_json: {}, is_active: true },
    ]);
    mockGetTTSVoices.mockImplementation(async (lang: string) => VOICE_FIXTURES[lang] || []);
  });

  it("filters voices strictly on Hindi -> Marathi -> English switches and replaces incompatible selection", async () => {
    render(<AutoTopicVideoPanel />);

    const langSelect = screen.getByLabelText("Language") as HTMLSelectElement;
    const voiceSelect = screen.getByLabelText("Teacher Voice") as HTMLSelectElement;

    // 1. Profile language 'hi' loads ONLY Hindi voices with Ahana default
    await waitFor(() => {
      expect(langSelect.value).toBe("hi");
      expect(Array.from(voiceSelect.options).map((o) => o.value)).toEqual(["ahana", "satvik"]);
      expect(voiceSelect.value).toBe("ahana");
    });

    // Manually pick Satvik (Hindi) and change another setting (Subject) -> Satvik preserved
    fireEvent.change(voiceSelect, { target: { value: "satvik" } });
    fireEvent.change(screen.getByLabelText(/Subject/i), { target: { value: "Physics" } });
    expect(voiceSelect.value).toBe("satvik");

    // 2. Switch Hindi -> Marathi: Satvik is incompatible -> replaced automatically by Vaidehi
    fireEvent.change(langSelect, { target: { value: "mr" } });
    await waitFor(() => {
      expect(Array.from(voiceSelect.options).map((o) => o.value)).toEqual(["vaidehi", "vasant"]);
      expect(voiceSelect.value).toBe("vaidehi");
    });

    // 3. Switch Marathi -> English: Vaidehi is incompatible -> replaced automatically by Charvi
    fireEvent.change(langSelect, { target: { value: "en" } });
    await waitFor(() => {
      expect(Array.from(voiceSelect.options).map((o) => o.value)).toEqual(["charvi", "anirban"]);
      expect(voiceSelect.value).toBe("charvi");
    });
  });

  it("never renders voices whose recommended_languages excludes the selected language", async () => {
    mockGetTTSVoices.mockResolvedValue([
      { voice_id: "vaidehi", display_name: "Vaidehi", tone: "", style_hint: "", recommended_languages: ["mr"], gender_hint: "female", is_default_for_language: true },
      { voice_id: "en_only", display_name: "English Leak", tone: "", style_hint: "", recommended_languages: ["en"], gender_hint: "female", is_default_for_language: false },
    ]);

    render(<AutoTopicVideoPanel />);
    const langSelect = screen.getByLabelText("Language") as HTMLSelectElement;
    const voiceSelect = screen.getByLabelText("Teacher Voice") as HTMLSelectElement;

    fireEvent.change(langSelect, { target: { value: "mr" } });
    await waitFor(() => {
      expect(Array.from(voiceSelect.options).map((o) => o.value)).toEqual(["vaidehi"]);
      expect(voiceSelect.value).toBe("vaidehi");
    });
  });
});
