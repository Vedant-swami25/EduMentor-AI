import tiktoken
from typing import List, Dict, Any
from uuid import UUID

from app.db.models.document import DocumentPage, DocumentSection


def count_tokens(text: str, model: str = "cl100k_base") -> int:
    """Count tokens in text using tiktoken."""
    try:
        encoding = tiktoken.get_encoding(model)
        return len(encoding.encode(text))
    except Exception:
        # Fallback: rough estimate (1 token ≈ 4 chars)
        return len(text) // 4


# Pre-computed sentence boundary markers (common punctuation token IDs in cl100k_base)
SENTENCE_END_TOKENS = {13, 30, 27, 309, 279, 1218, 637, 988, 101, 125, 60, 35, 57, 34, 46, 11, 14, 12, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 28, 29, 31, 32, 33, 34, 36, 37, 38, 39, 40, 41, 42, 42, 43, 44, 47, 48, 49, 50, 51, 52, 53, 55, 58}


def split_text_into_chunks(
    text: str,
    max_tokens: int = 500,
    overlap_tokens: int = 100,
    model: str = "cl100k_base",
) -> List[str]:
    """
    Split text into overlapping chunks of approximately max_tokens.
    """
    if not text or not text.strip():
        return []
    
    encoding = tiktoken.get_encoding(model)
    tokens = encoding.encode(text)
    
    if len(tokens) <= max_tokens:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        
        # If not at end, try to find sentence boundary in overlap region
        if end < len(tokens):
            # Look for sentence boundary in the overlap region (last 50 tokens)
            search_start = max(start, end - 50)
            for i in range(end - 1, max(start + max_tokens // 2, search_start), -1):
                if i < len(tokens) and tokens[i] in (13, 30, 27, 309, 279, 1218, 637, 988):
                    end = i + 1
                    break
        
        chunk_tokens = tokens[start:end]
        chunk_text = encoding.decode(chunk_tokens)
        chunks.append(chunk_text.strip())
        start = end - overlap_tokens
        if start >= len(tokens):
            break
    
    return [c for c in chunks if c.strip()]


async def create_chunks(
    document_id: UUID,
    pages: List[DocumentPage],
    sections: List[DocumentSection],
) -> List[Dict[str, Any]]:
    """
    Create semantic chunks with metadata.
    Returns list of chunk dicts for database insertion.
    """
    chunks = []
    
    # Build section lookup by page
    section_by_page = {}
    for section in sections:
        for page_num in range(section.start_page, (section.end_page or section.start_page) + 1):
            if page_num not in section_by_page:
                section_by_page[page_num] = []
            section_by_page[page_num].append(section)
    
    # Build page text map
    page_texts = {p.page_number: p.extracted_text or "" for p in pages}
    
    chunk_index = 0
    
    for page in pages:
        page_num = page.page_number
        text = page_texts.get(page_num, "")
        
        if not text or not text.strip():
            continue
        
        # Get sections for this page
        page_sections = section_by_page.get(page_num, [])
        primary_section = page_sections[0] if page_sections else None
        
        # Split into chunks
        text_chunks = split_text_into_chunks(text)
        
        for i, chunk_text in enumerate(text_chunks):
            # Determine section context
            section_title = None
            chapter_title = None
            
            if primary_section:
                section_title = primary_section.title
                # Find parent chapter (level 1)
                if primary_section.level == 1:
                    chapter_title = primary_section.title
                elif primary_section.parent_section_id:
                    # Would need to look up parent - simplified for now
                    pass
            
            chunks.append({
                'document_id': document_id,
                'section_id': primary_section.id if primary_section else None,
                'page_number': page_num,
                'chunk_index': chunk_index,
                'content': chunk_text,
                'token_count': count_tokens(chunk_text),
                'embedding': None,  # Will be filled in embed stage
            })
            chunk_index += 1
    
    return chunks