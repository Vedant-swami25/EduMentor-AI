from typing import List, Optional, Dict, Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.db.repositories.documents import DocumentRepository
from app.db.models.document import DocumentChunk, Document
from app.services.document_processing.embeddings import EmbeddingService
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("rag")


class RAGRetriever:
    """RAG retriever with user isolation for vector search."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DocumentRepository(session)
        self.embedding_service = EmbeddingService()
    
    async def retrieve(
        self,
        user_id: UUID,
        query: str,
        document_id: Optional[UUID] = None,
        top_k: int = 10,
        min_similarity: float = 0.3,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant chunks for a query with user isolation.
        Returns list of chunk dicts with similarity scores.
        """
        # Generate query embedding
        query_embedding = await self.embedding_service.embed_text(query)
        if not query_embedding:
            logger.warning("empty_query_embedding", user_id=str(user_id))
            return []
        
        # Vector search with user isolation
        chunks = await self.repo.vector_search(
            user_id=user_id,
            query_embedding=query_embedding,
            limit=top_k,
            document_id=document_id,
        )
        
        # Format results with similarity scores
        results = []
        for chunk in chunks:
            # Calculate cosine similarity (embedding is already normalized)
            if chunk.embedding:
                similarity = self._cosine_similarity(query_embedding, chunk.embedding)
                if similarity >= min_similarity:
                    # Get document and section info
                    doc = await self.session.get(Document, chunk.document_id)
                    section_title = None
                    chapter_title = None
                    
                    if chunk.section_id:
                        from app.db.models.document import DocumentSection
                        section = await self.session.get(DocumentSection, chunk.section_id)
                        if section:
                            section_title = section.title
                            if section.level == 1:
                                chapter_title = section.title
                    
                    results.append({
                        "chunk_id": str(chunk.id),
                        "document_id": str(chunk.document_id),
                        "document_name": doc.original_filename if doc else "Unknown",
                        "page_number": chunk.page_number,
                        "section_title": section_title,
                        "chapter_title": chapter_title,
                        "content": chunk.content,
                        "similarity": similarity,
                        "token_count": chunk.token_count,
                    })
        
        # Sort by similarity
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        import math
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)


class RAGContextBuilder:
    """Build compact context for RAG from retrieved chunks."""
    
    def __init__(self, max_context_tokens: int = 4000):
        self.max_context_tokens = max_context_tokens
    
    def build_context(
        self,
        chunks: List[Dict[str, Any]],
        query: str,
    ) -> str:
        """
        Build compact context string from retrieved chunks.
        Includes source citations for each chunk.
        """
        context_parts = []
        total_tokens = 0
        
        for i, chunk in enumerate(chunks):
            # Build citation header
            citation = self._build_citation(chunk, i + 1)
            
            # Estimate tokens (rough)
            chunk_text = chunk.get("content", "")
            chunk_tokens = len(chunk_text) // 4  # Rough estimate
            
            if total_tokens + chunk_tokens > self.max_context_tokens:
                break
            
            context_parts.append(f"[Source {i+1}] {citation}\n{chunk_text}")
            total_tokens += chunk_tokens
        
        return "\n\n---\n\n".join(context_parts)
    
    def _build_citation(self, chunk: Dict[str, Any], index: int) -> str:
        """Build citation string for a chunk."""
        parts = []
        
        doc_name = chunk.get("document_name", "Unknown Document")
        parts.append(doc_name)
        
        if chunk.get("page_number"):
            parts.append(f"Page {chunk['page_number']}")
        
        if chunk.get("section_title"):
            parts.append(f"Section: {chunk['section_title']}")
        
        if chunk.get("chapter_title") and chunk.get("chapter_title") != chunk.get("section_title"):
            parts.append(f"Chapter: {chunk['chapter_title']}")
        
        return " — ".join(parts)


class RAGService:
    """High-level RAG service combining retrieval and context building."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.retriever = RAGRetriever(session)
        self.context_builder = RAGContextBuilder()
    
    async def answer_question(
        self,
        user_id: UUID,
        question: str,
        document_id: Optional[UUID] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Answer a question using RAG with proper grounding.
        Returns answer with sources and grounded flag.
        """
        # Retrieve relevant chunks
        chunks = await self.retriever.retrieve(
            user_id=user_id,
            query=question,
            document_id=document_id,
            top_k=10,
        )
        
        if not chunks:
            return {
                "answer": "I couldn't find relevant information in your documents to answer this question.",
                "sources": [],
                "grounded": False,
            }
        
        # Build context
        context = self.context_builder.build_context(chunks, question)
        
        # Build sources for response
        sources = []
        for i, chunk in enumerate(chunks):
            sources.append({
                "document_id": chunk["document_id"],
                "document_name": chunk["document_name"],
                "page_number": chunk["page_number"],
                "section_title": chunk.get("section_title"),
                "chapter_title": chunk.get("chapter_title"),
                "chunk_preview": chunk["content"][:200] + "..." if len(chunk["content"]) > 200 else chunk["content"],
            })
        
        return {
            "context": context,
            "chunks": chunks,
            "sources": sources,
            "grounded": True,
        }