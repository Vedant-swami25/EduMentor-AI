import fitz  # pymupdf
import pdfplumber
from typing import List, Tuple
import io


async def extract_pdf(file_stream: io.BytesIO) -> List[Tuple[int, str]]:
    """
    Extract text from PDF using both PyMuPDF and pdfplumber.
    Returns list of (page_number, text) tuples.
    """
    file_stream.seek(0)
    content = file_stream.read()
    
    results = []
    
    # Try PyMuPDF first (faster, better for text)
    try:
        doc = fitz.open(stream=content, filetype="pdf")
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            if text and text.strip():
                results.append((page_num + 1, text.strip()))
        doc.close()
        
        if results:
            return results
    except Exception:
        pass
    
    # Fallback to pdfplumber (better for tables, complex layouts)
    try:
        file_stream.seek(0)
        with pdfplumber.open(file_stream) as pdf:
            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text and text.strip():
                    results.append((page_num + 1, text.strip()))
    except Exception:
        pass
    
    return results


async def extract_pdf_with_images(file_stream: io.BytesIO) -> List[Tuple[int, str, bytes]]:
    """
    Extract text and images from PDF for OCR processing.
    Returns list of (page_number, text, image_bytes) tuples.
    """
    file_stream.seek(0)
    content = file_stream.read()
    
    results = []
    
    doc = fitz.open(stream=content, filetype="pdf")
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # Get text
        text = page.get_text()
        
        # Get page as image (for OCR if needed)
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better OCR
        img_bytes = pix.tobytes("png")
        
        results.append((page_num + 1, text.strip(), img_bytes))
    
    doc.close()
    return results