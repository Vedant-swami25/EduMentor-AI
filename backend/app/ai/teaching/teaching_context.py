"""Student & curriculum personalization context builder for teaching prompts."""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.student_profiles import StudentProfileRepository
from app.services.curriculum.service import CurriculumService

LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi (Devanagari script; keep technical scientific/computing terms clear)",
    "hinglish": "Hinglish (natural mix of Hindi and English; keep technical terms in English)",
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
