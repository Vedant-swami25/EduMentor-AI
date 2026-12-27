from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.document import Document, DocumentPage, DocumentSection, DocumentChunk, DocumentProcessingJob
from app.db.models.document import ProcessingStatus, ProcessingStage, JobStatus


class DocumentRepository:
    """Repository for document operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, document: Document) -> Document:
        """Create a new document."""
        self.session.add(document)
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def get_by_id(self, document_id: UUID, user_id: UUID) -> Optional[Document]:
        """Get document by ID with ownership check."""
        result = await self.session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id_with_relations(self, document_id: UUID, user_id: UUID) -> Optional[Document]:
        """Get document with all relations."""
        result = await self.session.execute(
            select(Document)
            .options(
                selectinload(Document.pages),
                selectinload(Document.sections),
                selectinload(Document.chunks),
                selectinload(Document.processing_jobs),
            )
            .where(Document.id == document_id, Document.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
        status: Optional[ProcessingStatus] = None,
    ) -> List[Document]:
        """List documents for a user with pagination."""
        query = select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc())
        if status:
            query = query.where(Document.processing_status == status)
        query = query.limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count_by_user(self, user_id: UUID, status: Optional[ProcessingStatus] = None) -> int:
        """Count documents for a user."""
        query = select(func.count(Document.id)).where(Document.user_id == user_id)
        if status:
            query = query.where(Document.processing_status == status)
        result = await self.session.execute(query)
        return result.scalar_one()

    async def update(self, document: Document) -> Document:
        """Update document."""
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def delete(self, document: Document) -> None:
        """Delete document."""
        await self.session.delete(document)
        await self.session.flush()

    # Pages
    async def create_pages(self, pages: List[DocumentPage]) -> List[DocumentPage]:
        """Bulk create pages."""
        self.session.add_all(pages)
        await self.session.flush()
        return pages

    async def get_pages(self, document_id: UUID) -> List[DocumentPage]:
        """Get all pages for a document."""
        result = await self.session.execute(
            select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.page_number)
        )
        return list(result.scalars().all())

    # Sections
    async def create_sections(self, sections: List[DocumentSection]) -> List[DocumentSection]:
        """Bulk create sections."""
        self.session.add_all(sections)
        await self.session.flush()
        return sections

    async def get_sections(self, document_id: UUID) -> List[DocumentSection]:
        """Get all sections for a document."""
        result = await self.session.execute(
            select(DocumentSection).where(DocumentSection.document_id == document_id).order_by(DocumentSection.order_idx)
        )
        return list(result.scalars().all())

    # Chunks
    async def create_chunks(self, chunks: List[DocumentChunk]) -> List[DocumentChunk]:
        """Bulk create chunks with embeddings."""
        self.session.add_all(chunks)
        await self.session.flush()
        return chunks

    async def get_chunks_by_document(self, document_id: UUID) -> List[DocumentChunk]:
        """Get all chunks for a document."""
        result = await self.session.execute(
            select(DocumentChunk).where(DocumentChunk.document_id == document_id).order_by(DocumentChunk.chunk_index)
        )
        return list(result.scalars().all())

    async def vector_search(
        self,
        user_id: UUID,
        query_embedding: List[float],
        limit: int = 10,
        document_id: Optional[UUID] = None,
    ) -> List[DocumentChunk]:
        """Vector similarity search scoped to user's documents."""
        from sqlalchemy import text
        
        # Build query with cosine similarity
        query = """
            SELECT dc.* FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE d.user_id = :user_id
        """
        params = {"user_id": str(user_id), "limit": limit, "embedding": query_embedding}
        
        if document_id:
            query += " AND dc.document_id = :document_id"
            params["document_id"] = str(document_id)
        
        query += """
            ORDER BY dc.embedding <=> :embedding
            LIMIT :limit
        """
        
        result = await self.session.execute(text(query), params)
        chunks = []
        for row in result:
            chunk = DocumentChunk(
                id=row.id,
                document_id=row.document_id,
                section_id=row.section_id,
                page_number=row.page_number,
                chunk_index=row.chunk_index,
                content=row.content,
                token_count=row.token_count,
                embedding=row.embedding,
                created_at=row.created_at,
            )
            chunks.append(chunk)
        return chunks

    # Processing Jobs
    async def create_job(self, job: DocumentProcessingJob) -> DocumentProcessingJob:
        """Create processing job."""
        self.session.add(job)
        await self.session.flush()
        return job

    async def get_jobs(self, document_id: UUID) -> List[DocumentProcessingJob]:
        """Get all processing jobs for a document."""
        result = await self.session.execute(
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.document_id == document_id)
            .order_by(DocumentProcessingJob.created_at)
        )
        return list(result.scalars().all())

    async def get_latest_job(self, document_id: UUID, stage: ProcessingStage) -> Optional[DocumentProcessingJob]:
        """Get latest job for a specific stage."""
        result = await self.session.execute(
            select(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.document_id == document_id,
                DocumentProcessingJob.stage == stage.value,
            )
            .order_by(DocumentProcessingJob.created_at.desc())
        )
        return result.scalar_one_or_none()

    async def update_job(self, job: DocumentProcessingJob) -> DocumentProcessingJob:
        """Update processing job."""
        await self.session.flush()
        return job