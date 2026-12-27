from pptx import Presentation
from typing import List, Tuple
import io


async def extract_pptx(file_stream: io.BytesIO) -> List[Tuple[int, str]]:
    """
    Extract text from PPTX.
    Returns list of (slide_number, text) tuples.
    """
    file_stream.seek(0)
    content = file_stream.read()
    
    results = []
    
    try:
        prs = Presentation(io.BytesIO(content))
        for slide_num, slide in enumerate(prs.slides):
            texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for paragraph in shape.text_frame.paragraphs:
                        text = paragraph.text.strip()
                        if text:
                            texts.append(text)
            
            if texts:
                combined = "\n".join(texts)
                results.append((slide_num + 1, combined))
    except Exception as e:
        # Log error but don't fail completely
        pass
    
    return results