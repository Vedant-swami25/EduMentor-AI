import re
from typing import List, Dict, Any
from uuid import UUID


def detect_headings(text: str) -> List[Dict[str, Any]]:
    """
    Detect headings in text based on patterns.
    Returns list of heading dicts with level, title, position.
    """
    headings = []
    
    # Common heading patterns
    patterns = [
        # Numbered headings: 1., 1.1, 1.1.1, etc.
        (r'^(\d+(?:\.\d+)*)\s+(.+)$', lambda m: (len(m.group(1).split('.')), m.group(2).strip())),
        # Chapter/Section patterns
        (r'^(Chapter|Section|Unit|Lesson|Module)\s+(\d+[:.]?\s*)(.+)$', lambda m: (1, m.group(3).strip())),
        # All caps headings (short lines)
        (r'^([A-Z][A-Z\s]{2,50})$', lambda m: (2, m.group(1).strip())),
        # Title case headings with specific keywords
        (r'^(Introduction|Overview|Summary|Conclusion|Key Concepts|Learning Objectives|Exercises|Practice Problems|Examples?|Summary)\s*[:\-]?\s*(.*)$', lambda m: (2, m.group(1).strip() + (": " + m.group(2).strip() if m.group(2) else ""))),
    ]
    
    lines = text.split('\n')
    for i, line in enumerate(lines):
        line = line.strip()
        if not line or len(line) > 200:  # Skip empty or very long lines
            continue
        
        for pattern, extractor in patterns:
            match = re.match(pattern, line, re.IGNORECASE)
            if match:
                level, title = extractor(match)
                headings.append({
                    'level': min(level, 6),  # Cap at h6
                    'title': title,
                    'line_number': i,
                    'raw_line': line,
                })
                break
    
    return headings


def detect_chapter_boundaries(text: str, page_texts: Dict[int, str]) -> List[Dict[str, Any]]:
    """
    Detect chapter boundaries in a document.
    Returns list of chapter dicts.
    """
    chapters = []
    
    # Look for chapter markers across pages
    chapter_keywords = ['chapter', 'unit', 'module', 'lesson', 'section']
    
    for page_num, text in page_texts.items():
        lines = text.split('\n')
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            for keyword in chapter_keywords:
                if line_lower.startswith(keyword) and any(c.isdigit() for c in line):
                    # Extract chapter number
                    match = re.search(rf'{keyword}\s+(\d+)', line_lower)
                    chapter_num = match.group(1) if match else None
                    chapters.append({
                        'title': line.strip(),
                        'page': page_num,
                        'number': chapter_num,
                    })
                    break
    
    return chapters


def detect_structure(
    document_id: UUID,
    page_texts: Dict[int, str],
) -> List[Dict[str, Any]]:
    """
    Main structure detection function.
    Returns list of section dicts for database insertion.
    """
    sections = []
    
    # First, detect chapter-level structure
    chapters = detect_chapter_boundaries(text, page_texts)
    
    if not chapters:
        # Fallback: treat each page as a section if no chapters found
        for page_num, text in page_texts.items():
            if text.strip():
                sections.append({
                    'document_id': document_id,
                    'parent_section_id': None,
                    'title': f"Page {page_num}",
                    'level': 1,
                    'start_page': page_num,
                    'end_page': page_num,
                    'order_idx': page_num - 1,
                })
        return sections
    
    # Convert chapters to sections
    for i, chapter in enumerate(chapters):
        start_page = chapter['page']
        end_page = chapters[i + 1]['page'] - 1 if i + 1 < len(chapters) else max(page_texts.keys())
        
        sections.append({
            'document_id': document_id,
            'parent_section_id': None,
            'title': chapter['title'],
            'level': 1,
            'start_page': start_page,
            'end_page': end_page,
            'order_idx': i,
        })
        
        # Detect subsections within chapter pages
        for page_num in range(start_page, end_page + 1):
            if page_num not in page_texts:
                continue
            headings = detect_headings(page_texts[page_num])
            for heading in headings:
                if heading['level'] > 1:  # Only subsections
                    sections.append({
                        'document_id': document_id,
                        'parent_section_id': None,  # Will be updated after insert
                        'title': heading['title'],
                        'level': heading['level'],
                        'start_page': page_num,
                        'end_page': page_num,
                        'order_idx': len(sections),
                    })
    
    return sections