from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.stored_file import StoredFile


class StoredFileRepository:
    """Repository for StoredFile metadata operations (strictly owner-scoped)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, record: StoredFile) -> StoredFile:
        self.session.add(record)
        await self.session.flush()
        await self.session.refresh(record)
        return record

    async def get_by_id_for_user(
        self, file_id: UUID, user_id: UUID
    ) -> StoredFile | None:
        result = await self.session.execute(
            select(StoredFile).where(
                StoredFile.id == file_id,
                StoredFile.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: UUID,
        category: str | None = None,
        include_deleted: bool = False,
    ) -> list[StoredFile]:
        query = select(StoredFile).where(StoredFile.user_id == user_id)
        if not include_deleted:
            query = query.where(StoredFile.availability_status != "deleted")
        if category:
            query = query.where(StoredFile.file_category == category)
        query = query.order_by(desc(StoredFile.created_at))
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def mark_deleted(self, record: StoredFile) -> StoredFile:
        record.availability_status = "deleted"
        record.deleted_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(record)
        return record

    async def update_status(
        self,
        record: StoredFile,
        processing_status: str | None = None,
        availability_status: str | None = None,
    ) -> StoredFile:
        if processing_status is not None:
            record.processing_status = processing_status
        if availability_status is not None:
            record.availability_status = availability_status
        await self.session.flush()
        await self.session.refresh(record)
        return record
