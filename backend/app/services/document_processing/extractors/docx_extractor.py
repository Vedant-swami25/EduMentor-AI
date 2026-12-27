from docx import Document
from typing import List, Tuple
import io


async def extract_docx(file_stream: io.BytesIO) -> List[Tuple[int, str]]:
    """
    Extract text from DOCX.
    Returns list of (page_number, text) tuples.
    Note: DOCX doesn't have fixed pages, so we treat it as one "page".
    """
    file_stream.seek(0)
    content = file_stream.read()
    
    results = []
    
    try:
        doc = Document(io.BytesIO(content))
        texts = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if text:
                texts.append(text)
        
        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                row_texts = []
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text:
                        row_texts.append(cell_text)
                if row_texts:
                    texts.append(" | ".join(row_texts))
        
        if texts:
            combined = "\n\n".join(texts)
            results.append((1, combined))
    except Exception as e:
        pass
    
    return results