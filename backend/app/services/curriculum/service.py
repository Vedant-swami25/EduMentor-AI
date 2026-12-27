"""Centralized Curriculum Service — Single Source of Truth for EduMentorAI.

All modules (Learn, Onboarding, Dashboard, and future Teaching Room / Assessment /
Roadmap phases) must resolve curriculum entities through this service rather than
defining independent subject/chapter lists.
"""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Board, BoardType, Chapter, ClassLevel, Concept, State, Subject, Topic
from app.db.repositories.curriculum import CurriculumRepository


class CurriculumService:
    """Single source of truth for Board -> Class -> Subject -> Chapter -> Topic -> Concept."""

    def __init__(self, session: AsyncSession) -> None:
        self.repo = CurriculumRepository(session)

    async def list_boards(self) -> list[Board]:
        return await self.repo.get_boards()

    async def list_states(self, board_code: BoardType = BoardType.STATE_BOARD) -> list[State]:
        return await self.repo.get_states(board_code)

    async def validate_state(self, state_code: str) -> State | None:
        return await self.repo.get_state_by_code(state_code)

    async def list_classes(self, board_code: BoardType) -> list[ClassLevel]:
        return await self.repo.get_classes(board_code)

    async def list_subjects(
        self,
        class_level: int,
        board_code: BoardType,
        state_code: str | None = None,
    ) -> tuple[list[Subject], bool]:
        """Return (subjects, used_fallback_generic_state_subjects)."""
        if board_code == BoardType.STATE_BOARD and state_code:
            subjects = await self.repo.get_subjects(class_level, board_code, state_code)
            has_state_specific = any(s.state_code == state_code for s in subjects)
            return subjects, (len(subjects) > 0 and not has_state_specific)
        subjects = await self.repo.get_subjects(class_level, board_code, state_code)
        return subjects, False

    async def get_subjects_by_codes(self, codes: list[str]) -> list[Subject]:
        return await self.repo.get_subjects_by_codes(codes)

    async def get_subject(self, subject_code: str) -> Subject | None:
        return await self.repo.get_subject_by_code(subject_code)

    async def list_chapters(self, subject_code: str) -> list[Chapter] | None:
        subject = await self.repo.get_subject_by_code(subject_code)
        if subject is None:
            return None
        return await self.repo.get_chapters(subject_code)

    async def list_topics(self, chapter_id: UUID) -> list[Topic] | None:
        chapter = await self.repo.get_chapter_by_id(chapter_id)
        if chapter is None:
            return None
        return await self.repo.get_topics(chapter_id)

    async def list_concepts(self, topic_id: UUID) -> list[Concept] | None:
        topic = await self.repo.get_topic_by_id(topic_id)
        if topic is None:
            return None
        return await self.repo.get_concepts(topic_id)

    async def list_concept_prerequisites(self, concept_id: UUID) -> list[Concept]:
        return await self.repo.get_prerequisites(concept_id)
