"""Local document text & table extraction (PDF, DOCX, PPT/PPTX, TXT, Image inspection).

Always runs local extraction FIRST (PDF, DOCX, PPTX, TXT).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any


def _strip_nul(value: str) -> str:
    """Remove NUL bytes (0x00) that PostgreSQL UTF-8 columns strictly reject."""
    return value.replace("\x00", "") if "\x00" in value else value


def _clean_tables(tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for tbl in tables:
        rows = tbl.get("rows") or []
        cleaned.append(
            {"rows": [[_strip_nul(str(c)) if c is not None else "" for c in row] for row in rows if row]}
        )
    return cleaned


def is_garbled_font_text(text: str) -> bool:
    """Detect PDFs whose embedded fonts lack a valid ToUnicode map (dingbats/CID tokens)."""
    sample = (text or "").strip()
    if len(sample) < 30:
        return False
    cid_hits = sample.count("(cid:")
    if cid_hits >= 3:
        return True
    non_ws = [ch for ch in sample if not ch.isspace()]
    if not non_ws:
        return False
    weird = sum(
        1
        for ch in non_ws
        if (0x2460 <= ord(ch) <= 0x27BF) or (0xE000 <= ord(ch) <= 0xF8FF) or ord(ch) < 32
    )
    return (weird / len(non_ws)) > 0.35


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    extraction_method: str = "local"
    tables: list[dict[str, Any]] = field(default_factory=list)
    figure_refs: list[str] = field(default_factory=list)
    ocr_confidence: float | None = None
    ocr_warnings: list[str] = field(default_factory=list)
    visual_note: str | None = None


def extract_pdf_local(data: bytes) -> list[ExtractedPage]:
    """Extract text & basic image references per page using PyMuPDF (plus pdfplumber tables)."""
    import fitz  # PyMuPDF

    pages: list[ExtractedPage] = []
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ValueError("Corrupted or unreadable PDF file.") from exc
    try:
        for idx, page in enumerate(doc, start=1):
            text = _strip_nul((page.get_text("text") or "").strip())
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
                    pages[idx - 1].tables = _clean_tables(
                        [{"rows": tbl} for tbl in raw_tables if tbl]
                    )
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
        text = _strip_nul(para.text.strip())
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
        rows = [[_strip_nul(cell.text.strip()) for cell in row.cells] for row in tbl.rows]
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
                txt = _strip_nul(shape.text_frame.text.strip())
                if txt:
                    lines.append(txt)
            if shape.has_table:
                rows = [[_strip_nul(cell.text.strip()) for cell in row.cells] for row in shape.table.rows]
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
            text=_strip_nul(text.strip()),
            extraction_method="text",
        )
    ]


def inspect_image_local(data: bytes) -> list[ExtractedPage]:
    """Validate & inspect image dimensions locally; marks page for local OCR."""
    from PIL import Image, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()  # Force full decode to detect corrupt/truncated images
            w, h = img.size
            fmt = img.format or "IMAGE"
    except Image.DecompressionBombError as exc:
        raise ValueError("Image resolution exceeds safe processing limits.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Corrupted or unreadable image file.") from exc
    return [
        ExtractedPage(
            page_number=1,
            text="",
            extraction_method="image_needs_ocr",
            figure_refs=[f"image_{fmt}_{w}x{h}"],
            visual_note=(
                "Image preserved in your study library. OCR extracts printed text only; "
                "visual interpretation of diagrams and charts is not yet supported."
            ),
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
