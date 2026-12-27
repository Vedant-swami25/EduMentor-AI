from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.learning_state import StudentTopicProgress, StudentConceptMastery, Misconception, LearningEvent
from app.db.models.student_profile import StudentProfile


class LearningStateRepository:
    """Repository for learning state operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # Topic Progress
    async def get_topic_progress(self, student_profile_id: UUID, topic_id: UUID) -> Optional[StudentTopicProgress]:
        """Get student's progress on a topic."""
        result = await self.session.execute(
            select(StudentTopicProgress).where(
                StudentTopicProgress.student_profile_id == student_profile_id,
                StudentTopicProgress.topic_id == topic_id
            )
        )
        return result.scalar_one_or_none()

    async def get_all_topic_progress(self, student_profile_id: UUID) -> List[StudentTopicProgress]:
        """Get all topic progress for a student."""
        result = await self.session.execute(
            select(StudentTopicProgress).where(
                StudentTopicProgress.student_profile_id == student_profile_id
            )
        )
        return list(result.scalars().all())

    async def upsert_topic_progress(
        self,
        student_profile_id: UUID,
        topic_id: UUID,
        status: str,
        progress_pct: int,
        completed_at: Optional[str] = None,
    ) -> StudentTopicProgress:
        """Create or update topic progress."""
        progress = await self.get_topic_progress(student_profile_id, topic_id)
        if progress:
            progress.status = status
            progress.progress_pct = progress_pct
            if completed_at:
                from datetime import datetime
                progress.completed_at = datetime.fromisoformat(completed_at.replace('Z', '+00:00'))
        else:
            progress = StudentTopicProgress(
                student_profile_id=student_profile_id,
                topic_id=topic_id,
                status=status,
                progress_pct=progress_pct,
            )
            self.session.add(progress)
        await self.session.flush()
        return progress

    # Concept Mastery
    async def get_concept_mastery(self, student_profile_id: UUID, concept_id: UUID) -> Optional[StudentConceptMastery]:
        """Get student's mastery of a concept."""
        result = await self.session.execute(
            select(StudentConceptMastery).where(
                StudentConceptMastery.student_profile_id == student_profile_id,
                StudentConceptMastery.concept_id == concept_id
            )
        )
        return result.scalar_one_or_none()

    async def get_all_concept_mastery(self, student_profile_id: UUID) -> List[StudentConceptMastery]:
        """Get all concept mastery for a student."""
        result = await self.session.execute(
            select(StudentConceptMastery).where(
                StudentConceptMastery.student_profile_id == student_profile_id
            )
        )
        return list(result.scalars().all())

    async def upsert_concept_mastery(
        self,
        student_profile_id: UUID,
        concept_id: UUID,
        mastery_level: int,
        last_assessed_at: Optional[str] = None,
    ) -> StudentConceptMastery:
        """Create or update concept mastery."""
        mastery = await self.get_concept_mastery(student_profile_id, concept_id)
        if mastery:
            mastery.mastery_level = mastery_level
            mastery.assessment_count += 1
            if last_assessed_at:
                from datetime import datetime
                mastery.last_assessed_at = datetime.fromisoformat(last_assessed_at.replace('Z', '+00:00'))
        else:
            mastery = StudentConceptMastery(
                student_profile_id=student_profile_id,
                concept_id=concept_id,
                mastery_level=mastery_level,
                assessment_count=1,
            )
            if last_assessed_at:
                from datetime import datetime
                mastery.last_assessed_at = datetime.fromisoformat(last_assessed_at.replace('Z', '+00:00'))
            self.session.add(mastery)
        await self.session.flush()
        return mastery

    # Misconceptions
    async def create_misconception(
        self,
        student_profile_id: UUID,
        concept_id: UUID,
        description: str,
    ) -> Misconception:
        """Record a misconception."""
        misconception = Misconception(
            student_profile_id=student_profile_id,
            concept_id=concept_id,
            description=description,
        )
        self.session.add(misconception)
        await self.session.flush()
        return misconception

    async def get_misconceptions(self, student_profile_id: UUID) -> List[Misconception]:
        """Get all misconceptions for a student."""
        result = await self.session.execute(
            select(Misconception).where(
                Misconception.student_profile_id == student_profile_id
            )
        )
        return list(result.scalars().all())

    async def resolve_misconception(self, misconception_id: UUID) -> bool:
        """Mark a misconception as resolved."""
        from datetime import datetime
        result = await self.session.execute(
            select(Misconception).where(Misconception.id == misconception_id)
        )
        misconception = result.scalar_one_or_none()
        if misconception:
            misconception.resolved_at = datetime.utcnow()
            await self.session.flush()
            return True
        return False

    # Learning Events
    async def record_event(
        self,
        user_id: UUID,
        event_type: str,
        payload: dict,
    ) -> LearningEvent:
        """Record a learning event."""
        event = LearningEvent(
            user_id=user_id,
            event_type=event_type,
            payload=payload,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def get_events(
        self,
        user_id: UUID,
        event_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[LearningEvent]:
        """Get learning events for a user."""
        query = select(LearningEvent).where(LearningEvent.user_id == user_id)
        if event_type:
            query = query.where(LearningEvent.event_type == event_type)
        query = query.order_by(LearningEvent.created_at.desc()).limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())