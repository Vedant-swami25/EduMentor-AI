"""Local-first OCR pipeline using PyMuPDF + OpenCV + Tesseract (zero paid APIs).

Supports:
- Scanned / image-only PDF pages (rendered via PyMuPDF — no Ghostscript/Poppler needed)
- JPG, JPEG, and PNG images / textbook page photographs
- Printed English + Hindi (Devanagari) via ``eng+hin`` traineddata
- Preprocessing: EXIF orientation, upscaling, denoising, CLAHE contrast, deskewing
- Decompression-bomb guard, per-page timeout, page cap, and word-level confidence tracking

Honest limitation:
- Extracts text only; does NOT interpret diagrams, charts, or complex figures.
"""
from __future__ import annotations

import io
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("local_ocr")

# Guard against decompression-bomb attacks (~40 megapixels max)
Image.MAX_IMAGE_PIXELS = 40_000_000

_COMMON_TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    "/usr/bin/tesseract",
    "/usr/local/bin/tesseract",
)


@dataclass
class OCRPageOutput:
    text: str
    confidence: float  # 0.0 - 100.0 mean confidence over kept words
    word_count: int
    engine: str
    languages_used: str
    low_quality: bool = False
    warnings: list[str] = field(default_factory=list)


def _strip_nul(text: str) -> str:
    return text.replace("\x00", "") if "\x00" in text else text


def resolve_tesseract_cmd() -> str | None:
    """Locate the Tesseract executable cleanly across Windows & Linux."""
    candidates: list[str] = []
    if settings.TESSERACT_CMD:
        candidates.append(settings.TESSERACT_CMD)
    on_path = shutil.which("tesseract")
    if on_path:
        candidates.append(on_path)
    candidates.extend(_COMMON_TESSERACT_PATHS)
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        candidates.append(str(Path(local_app) / "Programs" / "Tesseract-OCR" / "tesseract.exe"))

    for cand in candidates:
        p = Path(cand)
        if p.is_file():
            return str(p)
    return None


def resolve_tessdata_dir(tesseract_cmd: str | None = None) -> str | None:
    """Prefer explicit TESSDATA_DIR, then D:\\EduMentorAI\\processing\\tessdata, then install tessdata."""
    candidates: list[Path] = []
    if settings.TESSDATA_DIR:
        candidates.append(Path(settings.TESSDATA_DIR))
    candidates.append(Path(settings.LOCAL_STORAGE_ROOT) / "processing" / "tessdata")
    if tesseract_cmd:
        candidates.append(Path(tesseract_cmd).resolve().parent / "tessdata")

    for d in candidates:
        if d.is_dir() and any(d.glob("*.traineddata")):
            return str(d)
    return None


def list_installed_languages(
    tesseract_cmd: str | None = None,
    tessdata_dir: str | None = None,
) -> list[str]:
    """Return sorted language codes available to Tesseract (excluding osd)."""
    td = tessdata_dir or resolve_tessdata_dir(tesseract_cmd)
    langs: set[str] = set()
    search_dirs: list[Path] = []
    if td:
        search_dirs.append(Path(td))
    if tesseract_cmd:
        search_dirs.append(Path(tesseract_cmd).resolve().parent / "tessdata")
    for d in search_dirs:
        if d.is_dir():
            for f in d.glob("*.traineddata"):
                if f.stem.lower() != "osd":
                    langs.add(f.stem)
    return sorted(langs)


def select_ocr_languages(
    requested: str,
    tesseract_cmd: str | None = None,
    tessdata_dir: str | None = None,
) -> tuple[str, list[str]]:
    """Intersect requested languages with installed traineddata; return (lang_spec, warnings)."""
    installed = set(list_installed_languages(tesseract_cmd, tessdata_dir))
    req_list = [part.strip() for part in (requested or "eng").split("+") if part.strip()]
    warnings: list[str] = []

    if not installed:
        return "eng", ["Could not enumerate installed OCR languages; attempting default 'eng'."]

    usable = [lang for lang in req_list if lang in installed]
    missing = [lang for lang in req_list if lang not in installed]
    if missing:
        warnings.append(
            f"OCR language pack(s) not installed locally: {', '.join(missing)}. "
            f"Available: {', '.join(sorted(installed))}."
        )
    if not usable:
        fallback = "eng" if "eng" in installed else sorted(installed)[0]
        warnings.append(f"Falling back to installed OCR language '{fallback}'.")
        return fallback, warnings
    return "+".join(usable), warnings


def is_local_ocr_available() -> bool:
    return bool(settings.LOCAL_OCR_ENABLED and resolve_tesseract_cmd() is not None)


def get_ocr_status() -> dict:
    exe = resolve_tesseract_cmd()
    td = resolve_tessdata_dir(exe)
    langs = list_installed_languages(exe, td) if exe else []
    return {
        "enabled": settings.LOCAL_OCR_ENABLED,
        "available": bool(settings.LOCAL_OCR_ENABLED and exe),
        "engine": "tesseract" if exe else None,
        "tessdata_dir": td,
        "requested_languages": settings.OCR_LANGUAGES,
        "installed_languages": langs,
        "max_pages": settings.OCR_MAX_PAGES,
        "min_confidence": settings.OCR_MIN_CONFIDENCE,
        "diagram_interpretation_supported": False,
    }


def _deskew_gray(gray: np.ndarray) -> np.ndarray:
    """Correct minor page tilt (0.5°–15°) using text pixel orientation."""
    try:
        inverted = cv2.bitwise_not(gray)
        _, thresh = cv2.threshold(inverted, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 200:
            return gray
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        elif angle > 45:
            angle = 90 - angle
        else:
            angle = -angle
        if abs(angle) < 0.5 or abs(angle) > 15.0:
            return gray
        h, w = gray.shape[:2]
        center = (w // 2, h // 2)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(
            gray,
            matrix,
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
    except Exception:
        return gray


def preprocess_image_for_ocr(image_bytes: bytes) -> tuple[np.ndarray, dict]:
    """Validate, orient, enhance contrast, denoise, and deskew an image for OCR."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as raw_img:
            raw_img.load()  # Force full decode to catch truncated/corrupt files
            fmt = raw_img.format or "IMAGE"
            orig_w, orig_h = raw_img.size
            if orig_w < 16 or orig_h < 16:
                raise ValueError(f"Image dimensions too small for OCR ({orig_w}x{orig_h}).")
            oriented = ImageOps.exif_transpose(raw_img).convert("RGB")
            rgb = np.array(oriented)
    except Image.DecompressionBombError as exc:
        raise ValueError("Image resolution exceeds safe processing limits.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Corrupted or unreadable image file.") from exc

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    # Upscale low-resolution photos conservatively; downscale extreme sizes for speed/RAM
    h, w = gray.shape[:2]
    longest = max(h, w)
    if longest < 1200:
        scale = min(2.0, 1400.0 / max(1, longest))
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    elif longest > 3000:
        scale = 3000.0 / float(longest)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    # Gentle noise reduction + local contrast enhancement (helps phone textbook photos)
    denoised = cv2.bilateralFilter(gray, d=5, sigmaColor=50, sigmaSpace=50)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    deskewed = _deskew_gray(enhanced)

    # Clean binarization for uneven backgrounds while keeping text strokes crisp
    binary = cv2.adaptiveThreshold(
        deskewed,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )

    meta = {"format": fmt, "width": orig_w, "height": orig_h}
    return binary, meta


def _is_blank_image(gray_or_bin: np.ndarray) -> bool:
    """Detect completely blank/uniform pages so OCR doesn't waste time or emit noise."""
    std = float(np.std(gray_or_bin))
    if std < 3.0:
        return True
    dark_ratio = float(np.mean(gray_or_bin < 180))
    return dark_ratio < 0.0005


def _run_tesseract(
    img_array: np.ndarray,
    *,
    lang_spec: str,
    tesseract_cmd: str,
    tessdata_dir: str | None,
    timeout_sec: int,
) -> tuple[str, float, int]:
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    config = "--oem 3 --psm 3"
    # Set TESSDATA_PREFIX instead of quoted --tessdata-dir (Windows pytesseract quoting breaks literal quotes)
    prev_prefix = os.environ.get("TESSDATA_PREFIX")
    if tessdata_dir:
        os.environ["TESSDATA_PREFIX"] = tessdata_dir

    started = time.perf_counter()
    try:
        data = pytesseract.image_to_data(
            img_array,
            lang=lang_spec,
            config=config,
            output_type=pytesseract.Output.DICT,
            timeout=timeout_sec,
        )
    finally:
        if tessdata_dir:
            if prev_prefix is None:
                os.environ.pop("TESSDATA_PREFIX", None)
            else:
                os.environ["TESSDATA_PREFIX"] = prev_prefix
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)

    lines_map: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []
    word_count = 0

    n = len(data.get("text", []))
    for i in range(n):
        word = _strip_nul(str(data["text"][i] or "")).strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except (ValueError, TypeError):
            conf = -1.0
        if conf >= 0:
            confidences.append(conf)
        # Keep words with reasonable confidence or longer alphanumeric/Devanagari tokens
        if conf >= 20 or len(word) >= 3:
            key = (
                int(data["block_num"][i]),
                int(data["par_num"][i]),
                int(data["line_num"][i]),
            )
            lines_map.setdefault(key, []).append(word)
            word_count += 1

    text_lines = [" ".join(words) for words in lines_map.values() if words]
    full_text = "\n".join(text_lines).strip()
    mean_conf = round(sum(confidences) / len(confidences), 1) if confidences else 0.0
    logger.info(
        "tesseract_ocr_page_done",
        lang=lang_spec,
        word_count=word_count,
        mean_confidence=mean_conf,
        elapsed_ms=elapsed_ms,
    )
    return full_text, mean_conf, word_count


def ocr_image_bytes(
    image_bytes: bytes,
    *,
    requested_languages: str | None = None,
    timeout_sec: int | None = None,
) -> OCRPageOutput:
    """Run preprocessing + local Tesseract OCR on image bytes (JPG/PNG/rendered PDF page)."""
    if not settings.LOCAL_OCR_ENABLED:
        return OCRPageOutput(
            text="",
            confidence=0.0,
            word_count=0,
            engine="disabled",
            languages_used="",
            low_quality=True,
            warnings=["Local OCR is disabled (LOCAL_OCR_ENABLED=false)."],
        )

    exe = resolve_tesseract_cmd()
    if not exe:
        return OCRPageOutput(
            text="",
            confidence=0.0,
            word_count=0,
            engine="unavailable",
            languages_used="",
            low_quality=True,
            warnings=["Local Tesseract OCR engine is not installed on this system."],
        )

    preprocessed, _meta = preprocess_image_for_ocr(image_bytes)
    if _is_blank_image(preprocessed):
        return OCRPageOutput(
            text="",
            confidence=0.0,
            word_count=0,
            engine="tesseract",
            languages_used="",
            low_quality=True,
            warnings=["Image or page appears blank — no readable text detected."],
        )

    tessdata = resolve_tessdata_dir(exe)
    lang_spec, warnings = select_ocr_languages(
        requested_languages or settings.OCR_LANGUAGES,
        tesseract_cmd=exe,
        tessdata_dir=tessdata,
    )
    t_out = timeout_sec or settings.OCR_PAGE_TIMEOUT_SECONDS

    try:
        text, conf, words = _run_tesseract(
            preprocessed,
            lang_spec=lang_spec,
            tesseract_cmd=exe,
            tessdata_dir=tessdata,
            timeout_sec=t_out,
        )
    except Exception as exc:
        if "timeout" in str(exc).lower():
            return OCRPageOutput(
                text="",
                confidence=0.0,
                word_count=0,
                engine="tesseract",
                languages_used=lang_spec,
                low_quality=True,
                warnings=[f"OCR timed out after {t_out}s on this page."],
            )
        logger.warning(
            "tesseract_ocr_error",
            lang=lang_spec,
            error_type=type(exc).__name__,
            detail=str(exc)[:300],
        )
        return OCRPageOutput(
            text="",
            confidence=0.0,
            word_count=0,
            engine="tesseract",
            languages_used=lang_spec,
            low_quality=True,
            warnings=[f"OCR failed: {type(exc).__name__}"],
        )

    low_q = words == 0 or conf < settings.OCR_MIN_CONFIDENCE
    if words == 0:
        warnings.append("No readable text could be extracted by OCR.")
    elif conf < settings.OCR_MIN_CONFIDENCE:
        warnings.append(
            f"OCR confidence is low ({conf:.1f}% < {settings.OCR_MIN_CONFIDENCE:.0f}%). "
            "Try uploading a sharper, brighter, or straighter photo."
        )

    return OCRPageOutput(
        text=text,
        confidence=conf,
        word_count=words,
        engine="tesseract",
        languages_used=lang_spec,
        low_quality=low_q,
        warnings=warnings,
    )


def render_pdf_page_to_png(pdf_bytes: bytes, page_number: int, dpi: int | None = None) -> bytes:
    """Render a single 1-indexed PDF page to PNG using PyMuPDF (no Poppler/Ghostscript)."""
    import fitz

    target_dpi = dpi or settings.OCR_RENDER_DPI
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        if page_number < 1 or page_number > len(doc):
            raise ValueError(f"PDF page {page_number} out of range (1..{len(doc)}).")
        page = doc[page_number - 1]
        pix = page.get_pixmap(dpi=target_dpi, colorspace=fitz.csRGB, alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()
