"""Local document text & table extraction (PDF, DOCX, PPT/PPTX, TXT, Image inspection).

Always runs local extraction FIRST before considering paid Mistral OCR 4.1.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    extraction_method: str = "local"
    tables: list[dict[str, Any]] = field(default_factory=list)
    figure_refs: list[str] = field(default_factory=list)


def extract_pdf_local(data: bytes) -> list[ExtractedPage]:
    """Extract text & basic image references per page using PyMuPDF (plus pdfplumber tables)."""
    import fitz  # PyMuPDF

    pages: list[ExtractedPage] = []
    doc = fitz.open(stream=data, filetype="pdf")
    try:
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            images = page.get_images(full=False)
            figure_refs = [f"page_{idx}_img_{i}" for i in range(1, len(images) + 1)]
            pages.append(
                ExtractedPage(
                    page_number=idx,
                    text=text,
                    extraction_method="pymupdf",
                    figure_refs=figure_refs,
                )
            )
    finally:
        doc.close()

    # Best-effort table extraction via pdfplumber for text-rich PDFs
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                if idx - 1 >= len(pages):
                    break
                raw_tables = page.extract_tables() or []
                if raw_tables:
                    pages[idx - 1].tables = [
                        {"rows": [[c or "" for c in row] for row in tbl]}
                        for tbl in raw_tables
                        if tbl
                    ]
    except Exception:
        # Table extraction is best-effort and must not fail text extraction
        pass

    return pages


def extract_docx_local(data: bytes) -> list[ExtractedPage]:
    """Extract paragraphs (preserving headings) and tables from DOCX."""
    from docx import Document as DocxDocument

    doc = DocxDocument(io.BytesIO(data))
    lines: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "").lower()
        if "heading 1" in style_name:
            lines.append(f"# {text}")
        elif "heading 2" in style_name:
            lines.append(f"## {text}")
        elif "heading 3" in style_name:
            lines.append(f"### {text}")
        else:
            lines.append(text)

    tables: list[dict[str, Any]] = []
    for tbl in doc.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in tbl.rows]
        if rows:
            tables.append({"rows": rows})

    return [
        ExtractedPage(
            page_number=1,
            text="\n\n".join(lines),
            extraction_method="python-docx",
            tables=tables,
        )
    ]


def extract_pptx_local(data: bytes) -> list[ExtractedPage]:
    """Extract slide text and tables from PPTX (each slide maps to a page_number)."""
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    pages: list[ExtractedPage] = []
    for idx, slide in enumerate(prs.slides, start=1):
        lines: list[str] = []
        tables: list[dict[str, Any]] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = shape.text_frame.text.strip()
                if txt:
                    lines.append(txt)
            if shape.has_table:
                rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                if rows:
                    tables.append({"rows": rows})
        pages.append(
            ExtractedPage(
                page_number=idx,
                text="\n".join(lines),
                extraction_method="python-pptx",
                tables=tables,
            )
        )
    return pages


def extract_text_local(data: bytes) -> list[ExtractedPage]:
    """Decode TXT content cleanly (UTF-8 with latin-1 fallback)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", errors="replace")
    return [
        ExtractedPage(
            page_number=1,
            text=text.strip(),
            extraction_method="text",
        )
    ]


def inspect_image_local(data: bytes) -> list[ExtractedPage]:
    """Images always require OCR for text extraction; inspect dimensions locally."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as img:
        w, h = img.size
        fmt = img.format or "IMAGE"
    return [
        ExtractedPage(
            page_number=1,
            text="",
            extraction_method="image_needs_ocr",
            figure_refs=[f"image_{fmt}_{w}x{h}"],
        )
    ]


def parse_document_locally(data: bytes, mime_type: str, filename: str) -> list[ExtractedPage]:
    """Dispatch local extraction by MIME type / extension."""
    mime = (mime_type or "").split(";", 1)[0].strip().lower()
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if mime == "application/pdf" or ext == "pdf":
        return extract_pdf_local(data)
    if (
        mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or ext == "docx"
    ):
        return extract_docx_local(data)
    if (
        mime == "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        or ext == "pptx"
    ):
        return extract_pptx_local(data)
    if ext == "ppt" or mime == "application/vnd.ms-powerpoint":
        raise ValueError(
            "Legacy binary .ppt format cannot be parsed locally without LibreOffice; please convert to .pptx or .pdf."
        )
    if mime in {"text/plain", "text/markdown"} or ext == "txt":
        return extract_text_local(data)
    if mime.startswith("image/") or ext in {"jpg", "jpeg", "png", "webp"}:
        return inspect_image_local(data)

    raise ValueError(f"Unsupported document format: mime='{mime}', ext='{ext}'.")
