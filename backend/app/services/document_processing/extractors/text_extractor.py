from typing import List, Tuple
import io


async def extract_text(file_stream: io.BytesIO) -> List[Tuple[int, str]]:
    """
    Extract text from plain text file.
    Returns list of (page_number, text) tuples.
    """
    file_stream.seek(0)
    content = file_stream.read()
    
    results = []
    
    try:
        # Try different encodings
        for encoding in ['utf-8', 'latin-1', 'cp1252']:
            try:
                text = content.decode(encoding)
                if text.strip():
                    results.append((1, text.strip()))
                    break
            except UnicodeDecodeError:
                continue
    except Exception:
        pass
    
    return results