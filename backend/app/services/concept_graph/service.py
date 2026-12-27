from typing import Optional, List
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.concept_graph import ConceptGraphRepository
from app.db.models.concept import Concept


class ConceptGraphService:
    """Service for concept graph operations (Phase 1 foundation)."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ConceptGraphRepository(session)

    async def get_concept(self, concept_id: UUID) -> Optional[Concept]:
        """Get a concept by ID."""
        return await self.repo.get_concept(concept_id)

    async def get_concepts_by_topic(self, topic_id: UUID) -> List[Concept]:
        """Get all concepts for a topic."""
        return await self.repo.get_concepts_by_topic(topic_id)

    async def get_prerequisites(self, concept_id: UUID) -> List[Concept]:
        """Get prerequisite concepts for a concept."""
        return await self.repo.get_prerequisites(concept_id)

    async def get_dependents(self, concept_id: UUID) -> List[Concept]:
        """Get concepts that depend on this concept."""
        return await self.repo.get_dependents(concept_id)

    async def add_prerequisite(self, concept_id: UUID, prerequisite_concept_id: UUID):
        """Add a prerequisite relationship."""
        return await self.repo.add_prerequisite(concept_id, prerequisite_concept_id)

    async def remove_prerequisite(self, concept_id: UUID, prerequisite_concept_id: UUID) -> bool:
        """Remove a prerequisite relationship."""
        return await self.repo.remove_prerequisite(concept_id, prerequisite_concept_id)