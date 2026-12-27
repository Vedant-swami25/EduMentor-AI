from typing import Optional, List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.concept import Concept, ConceptPrerequisite


class ConceptGraphRepository:
    """Repository for concept graph operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_concept(self, concept_id: UUID) -> Optional[Concept]:
        """Get concept by ID."""
        result = await self.session.execute(select(Concept).where(Concept.id == concept_id))
        return result.scalar_one_or_none()

    async def get_concepts_by_topic(self, topic_id: UUID) -> List[Concept]:
        """Get all concepts for a topic."""
        result = await self.session.execute(
            select(Concept).where(Concept.topic_id == topic_id)
        )
        return list(result.scalars().all())

    async def get_prerequisites(self, concept_id: UUID) -> List[Concept]:
        """Get prerequisite concepts for a concept."""
        result = await self.session.execute(
            select(Concept)
            .join(ConceptPrerequisite, ConceptPrerequisite.prerequisite_concept_id == Concept.id)
            .where(ConceptPrerequisite.concept_id == concept_id)
        )
        return list(result.scalars().all())

    async def get_dependents(self, concept_id: UUID) -> List[Concept]:
        """Get concepts that depend on this concept."""
        result = await self.session.execute(
            select(Concept)
            .join(ConceptPrerequisite, ConceptPrerequisite.concept_id == Concept.id)
            .where(ConceptPrerequisite.prerequisite_concept_id == concept_id)
        )
        return list(result.scalars().all())

    async def add_prerequisite(self, concept_id: UUID, prerequisite_concept_id: UUID) -> ConceptPrerequisite:
        """Add a prerequisite relationship."""
        prereq = ConceptPrerequisite(
            concept_id=concept_id,
            prerequisite_concept_id=prerequisite_concept_id
        )
        self.session.add(prereq)
        await self.session.flush()
        return prereq

    async def remove_prerequisite(self, concept_id: UUID, prerequisite_concept_id: UUID) -> bool:
        """Remove a prerequisite relationship."""
        result = await self.session.execute(
            select(ConceptPrerequisite).where(
                ConceptPrerequisite.concept_id == concept_id,
                ConceptPrerequisite.prerequisite_concept_id == prerequisite_concept_id
            )
        )
        prereq = result.scalar_one_or_none()
        if prereq:
            await self.session.delete(prereq)
            await self.session.flush()
            return True
        return False