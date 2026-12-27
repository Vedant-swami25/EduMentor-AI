from typing import Optional, List
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.learning_state import LearningStateRepository
from app.db.models.learning_state import StudentTopicProgress, StudentConceptMastery, Misconception, LearningEvent


class LearningStateService:
    """Service for learning state operations (Phase 1 foundation)."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = LearningStateRepository(session)

    # Topic Progress
    async def get_topic_progress(self, student_profile_id: UUID, topic_id: UUID) -> Optional[StudentTopicProgress]:
        """Get student's progress on a topic."""
        return await self.repo.get_topic_progress(student_profile_id, topic_id)

    async def get_all_topic_progress(self, student_profile_id: UUID) -> List[StudentTopicProgress]:
        """Get all topic progress for a student."""
        return await self.repo.get_all_topic_progress(student_profile_id)

    async def update_topic_progress(
        self,
        student_profile_id: UUID,
        topic_id: UUID,
        status: str,
        progress_pct: int,
        completed_at: Optional[str] = None,
    ) -> StudentTopicProgress:
        """Update student's topic progress."""
        return await self.repo.upsert_topic_progress(
            student_profile_id, topic_id, status, progress_pct, completed_at
        )

    # Concept Mastery
    async def get_concept_mastery(self, student_profile_id: UUID, concept_id: UUID) -> Optional[StudentConceptMastery]:
        """Get student's mastery of a concept."""
        return await self.repo.get_concept_mastery(student_profile_id, concept_id)

    async def get_all_concept_mastery(self, student_profile_id: UUID) -> List[StudentConceptMastery]:
        """Get all concept mastery for a student."""
        return await self.repo.get_all_concept_mastery(student_profile_id)

    async def update_concept_mastery(
        self,
        student_profile_id: UUID,
        concept_id: UUID,
        mastery_level: int,
        last_assessed_at: Optional[str] = None,
    ) -> StudentConceptMastery:
        """Update student's concept mastery."""
        return await self.repo.upsert_concept_mastery(
            student_profile_id, concept_id, mastery_level, last_assessed_at
        )

    # Misconceptions
    async def record_misconception(
        self,
        student_profile_id: UUID,
        concept_id: UUID,
        description: str,
    ) -> Misconception:
        """Record a misconception."""
        return await self.repo.create_misconception(student_profile_id, concept_id, description)

    async def get_misconceptions(self, student_profile_id: UUID) -> List[Misconception]:
        """Get all misconceptions for a student."""
        return await self.repo.get_misconceptions(student_profile_id)

    async def resolve_misconception(self, misconception_id: UUID) -> bool:
        """Mark a misconception as resolved."""
        return await self.repo.resolve_misconception(misconception_id)

    # Learning Events
    async def record_event(
        self,
        user_id: UUID,
        event_type: str,
        payload: dict,
    ) -> LearningEvent:
        """Record a learning event."""
        return await self.repo.record_event(user_id, event_type, payload)

    async def get_events(
        self,
        user_id: UUID,
        event_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[LearningEvent]:
        """Get learning events for a user."""
        return await self.repo.get_events(user_id, event_type, limit)