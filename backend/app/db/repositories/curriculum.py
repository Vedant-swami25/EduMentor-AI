from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Board,
    BoardType,
    Chapter,
    ClassLevel,
    Concept,
    ConceptPrerequisite,
    State,
    Subject,
    Topic,
)


class CurriculumRepository:
    """Repository for centralized curriculum data access."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # Boards
    async def get_boards(self) -> list[Board]:
        result = await self.session.execute(select(Board).order_by(Board.code))
        return list(result.scalars().all())

    # States
    async def get_states(self, board_code: BoardType = BoardType.STATE_BOARD) -> list[State]:
        result = await self.session.execute(
            select(State).where(State.board_code == board_code).order_by(State.name)
        )
        return list(result.scalars().all())

    async def get_state_by_code(self, code: str) -> State | None:
        result = await self.session.execute(select(State).where(State.code == code))
        return result.scalar_one_or_none()

    # Classes
    async def get_classes(self, board_code: BoardType) -> list[ClassLevel]:
        result = await self.session.execute(
            select(ClassLevel)
            .where(ClassLevel.board_code == board_code)
            .order_by(ClassLevel.level)
        )
        return list(result.scalars().all())

    # Subjects (state-aware for STATE_BOARD with generic fallback)
    async def get_subjects(
        self,
        class_level: int,
        board_code: BoardType,
        state_code: str | None = None,
    ) -> list[Subject]:
        class_result = await self.session.execute(
            select(ClassLevel).where(
                ClassLevel.level == class_level,
                ClassLevel.board_code == board_code,
            )
        )
        class_level_obj = class_result.scalar_one_or_none()
        if not class_level_obj:
            return []

        if board_code == BoardType.STATE_BOARD:
            if state_code:
                state_result = await self.session.execute(
                    select(Subject)
                    .where(
                        Subject.class_id == class_level_obj.id,
                        Subject.state_code == state_code,
                    )
                    .order_by(Subject.category, Subject.name)
                )
                state_subjects = list(state_result.scalars().all())
                if state_subjects:
                    return state_subjects

            # Fallback to generic state-board subjects when state has no custom set yet
            generic_result = await self.session.execute(
                select(Subject)
                .where(
                    Subject.class_id == class_level_obj.id,
                    Subject.state_code.is_(None),
                )
                .order_by(Subject.category, Subject.name)
            )
            return list(generic_result.scalars().all())

        result = await self.session.execute(
            select(Subject)
            .where(Subject.class_id == class_level_obj.id)
            .order_by(Subject.category, Subject.name)
        )
        return list(result.scalars().all())

    async def get_subjects_by_codes(self, codes: list[str]) -> list[Subject]:
        if not codes:
            return []
        result = await self.session.execute(
            select(Subject).where(Subject.code.in_(codes)).order_by(Subject.name)
        )
        return list(result.scalars().all())

    async def get_subject_by_code(self, code: str) -> Subject | None:
        result = await self.session.execute(select(Subject).where(Subject.code == code))
        return result.scalar_one_or_none()

    # Chapters
    async def get_chapters(self, subject_code: str) -> list[Chapter]:
        result = await self.session.execute(
            select(Chapter)
            .where(Chapter.subject_code == subject_code)
            .order_by(Chapter.order_idx, Chapter.name)
        )
        return list(result.scalars().all())

    async def get_chapter_by_id(self, chapter_id: UUID) -> Chapter | None:
        result = await self.session.execute(select(Chapter).where(Chapter.id == chapter_id))
        return result.scalar_one_or_none()

    # Topics
    async def get_topics(self, chapter_id: UUID) -> list[Topic]:
        result = await self.session.execute(
            select(Topic)
            .where(Topic.chapter_id == chapter_id)
            .order_by(Topic.order_idx, Topic.name)
        )
        return list(result.scalars().all())

    async def get_topic_by_id(self, topic_id: UUID) -> Topic | None:
        result = await self.session.execute(select(Topic).where(Topic.id == topic_id))
        return result.scalar_one_or_none()

    # Concepts & Prerequisites
    async def get_concepts(self, topic_id: UUID) -> list[Concept]:
        result = await self.session.execute(
            select(Concept)
            .where(Concept.topic_id == topic_id)
            .order_by(Concept.order_idx, Concept.name)
        )
        return list(result.scalars().all())

    async def get_prerequisites(self, concept_id: UUID) -> list[Concept]:
        result = await self.session.execute(
            select(Concept)
            .join(
                ConceptPrerequisite,
                ConceptPrerequisite.prerequisite_concept_id == Concept.id,
            )
            .where(ConceptPrerequisite.concept_id == concept_id)
        )
        return list(result.scalars().all())
