from typing import List, Optional
from uuid import UUID
import httpx
import base64
import io

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("ocr")


async def process_ocr_if_needed(
    document_id: UUID,
    page_images: List[bytes],
    page_texts: List[str],
) -> List[bool]:
    """
    Process OCR on pages with insufficient text using Mistral OCR.
    Returns list of booleans indicating if OCR was applied per page.
    """
    if not settings.MISTRAL_API_KEY:
        logger.warning("mistral_api_key_not_configured", document_id=str(document_id))
        return [False] * len(page_images)
    
    ocr_applied = []
    
    for i, (image_bytes, text) in enumerate(zip(page_images, page_texts)):
        # Check if text is sufficient (more than 100 chars)
        if text and len(text.strip()) > 100:
            ocr_applied.append(False)
            continue
        
        # Need OCR
        try:
            ocr_text = await mistral_ocr(image_bytes)
            if ocr_text:
                ocr_applied.append(True)
                logger.info("ocr_applied", document_id=str(document_id), page=i+1)
            else:
                ocr_applied.append(False)
        except Exception as e:
            logger.error("ocr_failed", document_id=str(document_id), page=i+1, error=str(e))
            ocr_applied.append(False)
    
    return ocr_applied


async def mistral_ocr(image_bytes: bytes) -> Optional[str]:
    """
    Call Mistral OCR API to extract text from image.
    """
    if not settings.MISTRAL_API_KEY:
        return None
    
    # Encode image to base64
    image_base64 = base64.b64encode(image_bytes).decode('utf-8')
    
    headers = {
        "Authorization": f"Bearer {settings.MISTRAL_API_KEY}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": "mistral-ocr-latest",
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Extract all text from this educational document page. Preserve formatting, mathematical notation, and structure. Return only the extracted text."
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_base64}"
                        }
                    }
                ]
            }
        ],
        "max_tokens": 4000,
    }
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(
                "https://api.mistral.ai/v1/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError as e:
            logger.error("mistral_ocr_http_error", status_code=e.response.status_code, error=e.response.text)
            return None
        except Exception as e:
            logger.error("mistral_ocr_error", error=str(e))
            return None