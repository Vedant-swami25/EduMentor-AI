from typing import Any
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LearningEvent


class LearningEventRepository:
    """Repository for append-only learning events."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self,
        user_id: UUID,
        event_type: str,
        payload: dict[str, Any] | None = None,
    ) -> LearningEvent:
        event = LearningEvent(
            user_id=user_id,
            event_type=event_type,
            payload=payload or {},
        )
        self.session.add(event)
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def list_recent(self, user_id: UUID, limit: int = 10) -> list[LearningEvent]:
        result = await self.session.execute(
            select(LearningEvent)
            .where(LearningEvent.user_id == user_id)
            .order_by(desc(LearningEvent.created_at))
            .limit(limit)
        )
        return list(result.scalars().all())
