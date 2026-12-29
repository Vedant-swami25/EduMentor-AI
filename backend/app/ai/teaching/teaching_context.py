"""Student & curriculum personalization context builder for teaching prompts."""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.student_profiles import StudentProfileRepository
from app.services.curriculum.service import CurriculumService

LANGUAGE_NAMES = {
    "en": "English (natural academic English script and terminology).",
    "hi": (
        "Hindi in Devanagari script (हिन्दी). ALL fields — lesson_title, learning_objectives, "
        "prerequisite_knowledge, introduction, simple_explanation, detailed_explanation, definitions, "
        "examples, real_world_applications, common_mistakes, important_points, "
        "knowledge_check_questions, summary, and suggested_next_topic — MUST be written in natural "
        "Hindi using Devanagari script. Keep only standard technical/academic terms and universal "
        "formulas/symbols in English where appropriate. Do NOT write Hindi in Roman letters and do "
        "NOT write the notes in English."
    ),
    "mr": (
        "Marathi in Devanagari script (मराठी). ALL fields — lesson_title, learning_objectives, "
        "prerequisite_knowledge, introduction, simple_explanation, detailed_explanation, definitions, "
        "examples, real_world_applications, common_mistakes, important_points, "
        "knowledge_check_questions, summary, and suggested_next_topic — MUST be written in natural "
        "Marathi using Devanagari script (e.g., 'प्रकाशसंश्लेषण म्हणजे काय?', 'उदाहरणार्थ', "
        "'थोडक्यात सारांश'). Do NOT generate Hindi instead of Marathi, do NOT write Marathi in "
        "Roman letters, and do NOT write the notes in English. Keep only standard technical/academic "
        "terms and universal formulas/symbols in English where appropriate."
    ),
    "hinglish": (
        "Hinglish using dual script: write ALL Hindi expressions, grammar, headings, and sentence "
        "flow in Devanagari script (हिन्दी), and keep standard English technical/academic terms in "
        "English script (e.g., 'अब हम समझते हैं कि photosynthesis का process कैसे काम करता है।'). "
        "Do NOT write Hindi words in Roman/English letters and do NOT write purely in English."
    ),
}


@dataclass
class TeachingContext:
    user_id: UUID
    education_level: str = "others"
    board: str | None = None
    board_region: str | None = None
    subjects: list[str] = field(default_factory=list)
    strong_subjects: list[str] = field(default_factory=list)
    weak_subjects: list[str] = field(default_factory=list)
    language: str = "en"

    @property
    def language_instruction(self) -> str:
        return LANGUAGE_NAMES.get(self.language, LANGUAGE_NAMES["en"])

    def to_prompt_summary(self) -> str:
        level_label = (
            "Independent / Custom Level"
            if self.education_level == "others"
            else self.education_level.replace("class_", "Class ")
        )
        lines = [f"- Student Level: {level_label}"]
        if self.board:
            board_label = "State Board" if self.board == "STATE_BOARD" else self.board
            if self.board_region:
                board_label += f" ({self.board_region})"
            lines.append(f"- Board: {board_label}")
        if self.subjects:
            lines.append(f"- Subjects: {', '.join(self.subjects)}")
        if self.strong_subjects:
            lines.append(f"- Strong Subjects: {', '.join(self.strong_subjects)}")
        if self.weak_subjects:
            lines.append(f"- Weak / Focus Subjects: {', '.join(self.weak_subjects)}")
        lines.append(f"- Output Language: {self.language_instruction}")
        return "\n".join(lines)


async def build_teaching_context(
    session: AsyncSession, user_id: UUID, language: str = "en"
) -> TeachingContext:
    repo = StudentProfileRepository(session)
    curriculum = CurriculumService(session)
    profile = await repo.get_by_user_id(user_id)
    if profile is None:
        return TeachingContext(user_id=user_id, language=language)

    enrolled_codes = await repo.get_enrolled_subjects(user_id)
    strong_codes = await repo.get_strong_subjects(user_id)
    weak_codes = await repo.get_weak_subjects(user_id)
    subj_rows = await curriculum.get_subjects_by_codes(enrolled_codes)
    name_map = {s.code: s.name for s in subj_rows}

    return TeachingContext(
        user_id=user_id,
        education_level=profile.education_level.value,
        board=profile.board.value if profile.board else None,
        board_region=profile.board_region,
        subjects=[name_map.get(c, c) for c in enrolled_codes],
        strong_subjects=[name_map.get(c, c) for c in strong_codes],
        weak_subjects=[name_map.get(c, c) for c in weak_codes],
        language=language,
    )
