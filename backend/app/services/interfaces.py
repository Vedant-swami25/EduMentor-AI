"""Clean service boundaries/interfaces for Phases 2–5.

No future-phase AI, OCR, RAG, video, avatar, assessment, or roadmap logic is
implemented in Phase 1. These abstract base classes define stable contracts so
later phases plug in cleanly without rewriting Phase 1.
"""
from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from app.services.storage.interface import FileMetadata, StorageService  # noqa: F401


class AIOrchestrator(ABC):
    """Phase 2+ cooperative AI orchestrator led by nvidia/nemotron-3-ultra-550b-a55b."""

    @abstractmethod
    async def orchestrate(
        self,
        task_type: str,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        raise NotImplementedError("AIOrchestrator is reserved for Phase 2+.")


class TeachingEngine(ABC):
    """Phase 2+ personalized lesson generation & interactive tutoring engine."""

    @abstractmethod
    async def generate_lesson(
        self,
        user_id: UUID,
        topic_id: UUID | None,
        custom_topic: str | None,
    ) -> dict[str, Any]:
        raise NotImplementedError("TeachingEngine is reserved for Phase 2+.")


class RAGService(ABC):
    """Phase 2+ document ingestion, chunking, and grounded retrieval service."""

    @abstractmethod
    async def retrieve_context(
        self,
        user_id: UUID,
        query: str,
        document_id: UUID | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        raise NotImplementedError("RAGService is reserved for Phase 2+.")


class AssessmentService(ABC):
    """Phase 4 assessment generation, grading, and misconception detection service."""

    @abstractmethod
    async def generate_assessment(
        self,
        user_id: UUID,
        topic_id: UUID,
    ) -> dict[str, Any]:
        raise NotImplementedError("AssessmentService is reserved for Phase 4.")


class RoadmapService(ABC):
    """Phase 5 concept-graph-driven adaptive roadmap service."""

    @abstractmethod
    async def generate_roadmap(self, user_id: UUID) -> dict[str, Any]:
        raise NotImplementedError("RoadmapService is reserved for Phase 5.")


class AvatarService(ABC):
    """Phase 3 AI teacher avatar animation and lip-sync service."""

    @abstractmethod
    async def render_avatar(
        self,
        audio_key: str,
        expression_plan: dict[str, Any],
    ) -> str:
        raise NotImplementedError("AvatarService is reserved for Phase 3.")


class VideoService(ABC):
    """Phase 3 multilingual teaching video composition service."""

    @abstractmethod
    async def compose_video(
        self,
        lesson_id: UUID,
        language: str,
    ) -> str:
        raise NotImplementedError("VideoService is reserved for Phase 3.")


class LearningStateService(ABC):
    """Phase 4+ mastery tracking, recovery state, and spaced repetition service."""

    @abstractmethod
    async def get_mastery_snapshot(self, user_id: UUID) -> dict[str, Any]:
        raise NotImplementedError("LearningStateService is reserved for Phase 4+.")


__all__ = [
    "AIOrchestrator",
    "TeachingEngine",
    "RAGService",
    "AssessmentService",
    "RoadmapService",
    "AvatarService",
    "VideoService",
    "LearningStateService",
    "StorageService",
    "FileMetadata",
]
