from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.connection import get_db
from app.db.models.enums import BoardType
from app.schemas.curriculum import (
    BoardResponse,
    ChapterResponse,
    ClassLevelResponse,
    ConceptResponse,
    StateResponse,
    SubjectResponse,
    TopicResponse,
)
from app.services.curriculum.service import CurriculumService

router = APIRouter(prefix="/curriculum", tags=["curriculum"])


@router.get("/boards", response_model=list[BoardResponse])
async def get_boards(
    session: AsyncSession = Depends(get_db),
) -> list[BoardResponse]:
    """List available education boards (CBSE, ICSE, State Board, Other)."""
    service = CurriculumService(session)
    boards = await service.list_boards()
    return [BoardResponse.model_validate(b) for b in boards]


@router.get("/states", response_model=list[StateResponse])
async def get_states(
    board: BoardType = Query(BoardType.STATE_BOARD, description="Board code"),
    session: AsyncSession = Depends(get_db),
) -> list[StateResponse]:
    """List configurable states/UTs for State Board selection."""
    service = CurriculumService(session)
    states = await service.list_states(board)
    return [StateResponse.model_validate(s) for s in states]


@router.get("/classes", response_model=list[ClassLevelResponse])
async def get_classes(
    board: BoardType = Query(..., description="Board code"),
    session: AsyncSession = Depends(get_db),
) -> list[ClassLevelResponse]:
    """List classes (1–12) available for a board."""
    service = CurriculumService(session)
    classes = await service.list_classes(board)
    return [ClassLevelResponse.model_validate(c) for c in classes]


@router.get("/subjects", response_model=list[SubjectResponse])
async def get_subjects(
    class_level: int = Query(..., ge=1, le=12, description="Class level (1-12)"),
    board: BoardType = Query(..., description="Board code"),
    state: str | None = Query(None, description="State code (for STATE_BOARD)"),
    session: AsyncSession = Depends(get_db),
) -> list[SubjectResponse]:
    """Dynamically fetch subjects by class level, board, and optional state."""
    service = CurriculumService(session)
    subjects, _ = await service.list_subjects(class_level, board, state)
    return [SubjectResponse.model_validate(s) for s in subjects]


@router.get("/subjects/{subject_code}/chapters", response_model=list[ChapterResponse])
async def get_chapters(
    subject_code: str,
    session: AsyncSession = Depends(get_db),
) -> list[ChapterResponse]:
    """List chapters within a subject (returns 404 if subject does not exist)."""
    service = CurriculumService(session)
    chapters = await service.list_chapters(subject_code)
    if chapters is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Subject not found: {subject_code}",
        )
    return [ChapterResponse.model_validate(c) for c in chapters]


@router.get("/chapters/{chapter_id}/topics", response_model=list[TopicResponse])
async def get_topics(
    chapter_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> list[TopicResponse]:
    """List topics within a chapter (returns 404 if chapter does not exist)."""
    service = CurriculumService(session)
    topics = await service.list_topics(chapter_id)
    if topics is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chapter not found: {chapter_id}",
        )
    return [TopicResponse.model_validate(t) for t in topics]


@router.get("/topics/{topic_id}/concepts", response_model=list[ConceptResponse])
async def get_concepts(
    topic_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> list[ConceptResponse]:
    """List concepts within a topic (returns 404 if topic does not exist)."""
    service = CurriculumService(session)
    concepts = await service.list_concepts(topic_id)
    if concepts is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Topic not found: {topic_id}",
        )
    return [ConceptResponse.model_validate(c) for c in concepts]


@router.get("/concepts/{concept_id}/prerequisites", response_model=list[ConceptResponse])
async def get_concept_prerequisites(
    concept_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> list[ConceptResponse]:
    """List prerequisite concepts for a concept (foundation for Phase 5 graph)."""
    service = CurriculumService(session)
    prereqs = await service.list_concept_prerequisites(concept_id)
    return [ConceptResponse.model_validate(c) for c in prereqs]
