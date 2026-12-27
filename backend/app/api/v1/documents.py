from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from uuid import UUID

from app.db.connection import get_db
from app.db.repositories.documents import DocumentRepository
from app.db.models.document import ProcessingStatus
from app.schemas.document import (
    DocumentUploadResponse,
    DocumentResponse,
    DocumentListItem,
    DocumentListResponse,
    DocumentAskRequest,
    DocumentAskResponse,
    DocumentProcessRequest,
)
from app.services.storage.factory import get_storage_service
from app.services.document_processing.service import DocumentProcessingService
from app.core.security import decode_token, verify_token_type

router = APIRouter(prefix="/documents", tags=["documents"])


async def get_current_user_id(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> UUID:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header",
        )

    token = auth_header.split(" ")[1]
    try:
        payload = decode_token(token)
        if not verify_token_type(payload, "access"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
            )

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )

        return UUID(user_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(e)}",
        )


# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # DOCX
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",  # PPTX
    "text/plain",
}

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


def validate_file(file: UploadFile) -> None:
    """Validate uploaded file."""
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds maximum allowed size of {MAX_FILE_SIZE // (1024*1024)}MB",
        )

    # Check MIME type
    content_type = file.content_type
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type: {content_type}. Allowed: PDF, DOCX, PPTX, TXT",
        )


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """Upload a document for processing."""
    validate_file(file)

    # Read file content
    content = await file.read()
    file_size = len(content)

    # Generate storage key
    import uuid
    storage_key = f"documents/{user_id}/{uuid.uuid4()}_{file.filename}"

    # Upload to storage
    storage_service = get_storage_service()
    import io
    file_metadata = await storage_service.upload_file(
        key=storage_key,
        file=io.BytesIO(content),
        content_type=file.content_type or "application/octet-stream",
    )

    # Create document record
    repo = DocumentRepository(session)
    document = Document(
        user_id=user_id,
        original_filename=file.filename,
        mime_type=file.content_type or "application/octet-stream",
        file_size=file_size,
        storage_key=storage_key,
        processing_status=ProcessingStatus.QUEUED,
    )
    document = await repo.create(document)

    # Create initial processing job
    from app.db.models.document import DocumentProcessingJob, ProcessingStage, JobStatus
    job = DocumentProcessingJob(
        document_id=document.id,
        stage="extract",
        status=JobStatus.PENDING,
    )
    session.add(job)
    await session.flush()

    # Trigger background processing
    import asyncio
    processing_service = DocumentProcessingService(session)
    asyncio.create_task(processing_service.process_document(document.id))

    return DocumentUploadResponse(
        document_id=document.id,
        status="queued",
        message="Document uploaded successfully. Processing started.",
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """List user's documents with pagination."""
    repo = DocumentRepository(session)
    
    status_enum = None
    if status_filter:
        try:
            status_enum = ProcessingStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    documents = await repo.list_by_user(user_id, limit=page_size, offset=(page - 1) * page_size, status=status_enum)
    total = await repo.count_by_user(user_id, status=status_enum)

    items = [
        DocumentListItem(
            id=doc.id,
            original_filename=doc.original_filename,
            mime_type=doc.mime_type,
            file_size=doc.file_size,
            page_count=doc.page_count,
            processing_status=doc.processing_status.value,
            extracted_text_available=doc.extracted_text_available,
            created_at=doc.created_at,
        )
        for doc in documents
    ]

    return DocumentListResponse(
        documents=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """Get document details with all relations."""
    repo = DocumentRepository(session)
    document = await repo.get_by_id_with_relations(document_id, user_id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return DocumentResponse(
        id=document.id,
        user_id=document.user_id,
        original_filename=document.original_filename,
        mime_type=document.mime_type,
        file_size=document.file_size,
        storage_key=document.storage_key,
        page_count=document.page_count,
        processing_status=document.processing_status.value,
        processing_error=document.processing_error,
        extracted_text_available=document.extracted_text_available,
        created_at=document.created_at,
        updated_at=document.updated_at,
        pages=[
            {"id": p.id, "document_id": p.document_id, "page_number": p.page_number, 
             "extracted_text": p.extracted_text, "ocr_applied": p.ocr_applied, "created_at": p.created_at}
            for p in document.pages
        ],
        sections=[
            {"id": s.id, "document_id": s.document_id, "parent_section_id": s.parent_section_id,
             "title": s.title, "level": s.level, "start_page": s.start_page, "end_page": s.end_page,
             "order_idx": s.order_idx, "created_at": s.created_at}
            for s in document.sections
        ],
        chunks=[
            {"id": c.id, "document_id": c.document_id, "section_id": c.section_id,
             "page_number": c.page_number, "chunk_index": c.chunk_index, "content": c.content,
             "token_count": c.token_count, "has_embedding": c.embedding is not None, "created_at": c.created_at}
            for c in document.chunks
        ],
        processing_jobs=[
            {"id": j.id, "document_id": j.document_id, "stage": j.stage, "status": j.status,
             "error_message": j.error_message, "started_at": j.started_at, 
             "completed_at": j.completed_at, "created_at": j.created_at}
            for j in document.processing_jobs
        ],
    )


@router.get("/{document_id}/status")
async def get_document_status(
    document_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """Get document processing status."""
    repo = DocumentRepository(session)
    document = await repo.get_by_id(document_id, user_id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    jobs = await repo.get_jobs(document_id)
    
    return {
        "document_id": document.id,
        "processing_status": document.processing_status.value,
        "processing_error": document.processing_error,
        "page_count": document.page_count,
        "extracted_text_available": document.extracted_text_available,
        "jobs": [
            {
                "id": j.id,
                "stage": j.stage,
                "status": j.status,
                "error_message": j.error_message,
                "started_at": j.started_at,
                "completed_at": j.completed_at,
            }
            for j in jobs
        ],
    }


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """Delete a document and its file from storage."""
    repo = DocumentRepository(session)
    document = await repo.get_by_id(document_id, user_id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # Delete from storage
    storage_service = get_storage_service()
    await storage_service.delete_file(document.storage_key)

    # Delete from database (cascades to pages, sections, chunks, jobs)
    await repo.delete(document)


@router.post("/{document_id}/process", response_model=DocumentUploadResponse)
async def reprocess_document(
    document_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """Re-trigger document processing."""
    repo = DocumentRepository(session)
    document = await repo.get_by_id(document_id, user_id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # Reset processing status
    document.processing_status = ProcessingStatus.QUEUED
    document.processing_error = None
    document.extracted_text_available = False
    await repo.update(document)

    # Clear old chunks and create new job
    from app.db.models.document import DocumentChunk, DocumentProcessingJob, ProcessingStage, JobStatus
    await session.execute(
        delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
    )
    await session.execute(
        delete(DocumentProcessingJob).where(DocumentProcessingJob.document_id == document_id)
    )

    job = DocumentProcessingJob(
        document_id=document.id,
        stage="extract",
        status=JobStatus.PENDING,
    )
    session.add(job)
    await session.flush()

    # Trigger background processing
    import asyncio
    processing_service = DocumentProcessingService(session)
    asyncio.create_task(processing_service.process_document(document.id))

    return DocumentUploadResponse(
        document_id=document.id,
        status="queued",
        message="Document reprocessing started.",
    )


@router.post("/{document_id}/ask", response_model=DocumentAskResponse)
async def ask_document(
    document_id: UUID,
    request: DocumentAskRequest,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
):
    """Ask a question about a document (RAG)."""
    repo = DocumentRepository(session)
    document = await repo.get_by_id(document_id, user_id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    if document.processing_status != ProcessingStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document processing not completed",
        )

    # Use AI orchestrator for RAG
    from app.services.ai_orchestrator.orchestrator import AIOrchestrator
    orchestrator = AIOrchestrator(session)
    
    result = await orchestrator.answer_document_question(
        user_id=user_id,
        document_id=document_id,
        question=request.question,
        language=request.language,
    )

    return DocumentAskResponse(
        answer=result.answer,
        sources=[
            SourceCitation(
                document_id=s.document_id,
                document_name=s.document_name,
                page_number=s.page_number,
                section_title=s.section_title,
                chapter_title=s.chapter_title,
                chunk_preview=s.chunk_preview,
            )
            for s in result.sources
        ],
        grounded=result.grounded,
        language=request.language,
    )


# Need to import Request for get_current_user_id
from fastapi import Request