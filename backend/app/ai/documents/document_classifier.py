"""Detect whether extracted pages are text-based or scanned / image-based requiring OCR."""
from __future__ import annotations

from dataclasses import dataclass

from app.ai.documents.document_parser import ExtractedPage

MIN_CHARS_FOR_TEXT_PAGE = 40


@dataclass
class PageClassification:
    page_number: int
    needs_ocr: bool
    reason: str


@dataclass
class DocumentClassification:
    ocr_required: bool
    pages_needing_ocr: list[int]
    page_results: list[PageClassification]


class DocumentClassifier:
    """Identifies pages with little/no extractable text so paid OCR is invoked only when needed."""

    def __init__(self, min_chars_per_page: int = MIN_CHARS_FOR_TEXT_PAGE) -> None:
        self.min_chars_per_page = min_chars_per_page

    def classify(self, pages: list[ExtractedPage]) -> DocumentClassification:
        results: list[PageClassification] = []
        ocr_pages: list[int] = []

        for page in pages:
            char_count = len((page.text or "").strip())
            if page.extraction_method == "image_needs_ocr":
                results.append(
                    PageClassification(page.page_number, True, "Image file requires OCR.")
                )
                ocr_pages.append(page.page_number)
            elif page.extraction_method == "pymupdf" and char_count < self.min_chars_per_page:
                results.append(
                    PageClassification(
                        page.page_number,
                        True,
                        f"Low extracted text ({char_count} chars); page appears scanned.",
                    )
                )
                ocr_pages.append(page.page_number)
            else:
                results.append(
                    PageClassification(
                        page.page_number,
                        False,
                        "Sufficient local text extracted."
                        if char_count >= self.min_chars_per_page
                        else "Native text document; OCR not applicable.",
                    )
                )

        return DocumentClassification(
            ocr_required=len(ocr_pages) > 0,
            pages_needing_ocr=ocr_pages,
            page_results=results,
        )
