"""Comprehensive local OCR pipeline tests (PyMuPDF + OpenCV + Tesseract eng+hin).

Covers all 12 required cases using generated local fixtures — ZERO private files
uploaded to external services.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import fitz
import pytest
from httpx import AsyncClient
from PIL import Image, ImageDraw, ImageFont

from app.ai.documents.local_ocr import (
    get_ocr_status,
    is_local_ocr_available,
    ocr_image_bytes,
    select_ocr_languages,
)
from app.ai.providers.base_provider import ProviderResponse, ProviderUsage
from app.ai.providers.jina_provider import EmbeddingResult, JinaProvider
from app.ai.providers.nvidia_provider import NvidiaProvider

DIM = 1024


def _unit_vec(idx: int) -> list[float]:
    v = [0.0] * DIM
    v[idx] = 1.0
    return v


def _get_font(size: int, devanagari: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\Nirmala.ttc", r"C:\Windows\Fonts\mangal.ttf"]
        if devanagari
        else [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
    )
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size=size)
    return ImageFont.load_default()


def _make_text_image_bytes(
    lines: list[str],
    *,
    fmt: str = "PNG",
    size: tuple[int, int] = (1400, 600),
    rotate: float = 0.0,
    devanagari: bool = False,
) -> bytes:
    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    font = _get_font(44, devanagari=devanagari)
    y = 70
    for line in lines:
        draw.text((70, y), line, fill="black", font=font)
        y += 80
    if rotate:
        img = img.rotate(rotate, expand=True, fillcolor="white")
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_scanned_pdf_bytes(page_images: list[bytes]) -> bytes:
    doc = fitz.open()
    for img_bytes in page_images:
        page = doc.new_page(width=612, height=300)
        page.insert_image(page.rect, stream=img_bytes)
    data = doc.tobytes()
    doc.close()
    return data


def _make_text_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


async def _register_onboard(client: AsyncClient, email: str) -> dict[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "OCR Tester",
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    ob = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={"education_level": "others"},
    )
    assert ob.status_code == 201, ob.text
    return headers


def test_tesseract_installed_with_eng_and_hin():
    assert is_local_ocr_available() is True
    st = get_ocr_status()
    assert st["engine"] == "tesseract"
    assert "eng" in st["installed_languages"]
    assert "hin" in st["installed_languages"]
    assert st["diagram_interpretation_supported"] is False

    # Unsupported language falls back cleanly with warning
    spec, warns = select_ocr_languages("xyz_unknown+eng")
    assert spec == "eng"
    assert len(warns) == 1


@pytest.mark.asyncio
async def test_local_ocr_full_12_case_matrix(client: AsyncClient, monkeypatch):
    async def fake_embed(self, texts: list[str], *, task: str = "retrieval.passage", batch_size: int = 32):
        return EmbeddingResult(
            embeddings=[_unit_vec(0) if ("newton" in t.lower() or "force" in t.lower()) else _unit_vec(1) for t in texts],
            model="jina-embeddings-v5-text-small",
            dimension=DIM,
            task=task,
            usage=ProviderUsage(embedding_tokens=15 * len(texts)),
        )

    async def fake_nvidia(self, prompt: str, **kwargs):
        if kwargs.get("json_mode"):
            payload = {
                "lesson_title": "Newton's Second Law (Scanned Notes)",
                "learning_objectives": ["Understand F = m * a"],
                "prerequisite_knowledge": ["Mass and acceleration"],
                "introduction": "Force causes acceleration.",
                "main_concepts": [{"title": "Force Formula", "explanation": "F equals m times a."}],
                "step_by_step_explanations": [],
                "examples": ["Pushing a cart"],
                "real_world_applications": ["Rockets"],
                "common_mistakes": ["Mixing mass and weight"],
                "knowledge_check_questions": [],
                "summary": ["Force is proportional to acceleration."],
                "suggested_next_topic": "Newton's Third Law",
            }
            return ProviderResponse(
                text=json.dumps(payload),
                model="nvidia/nemotron-3.5-super-vl-120b-a12b",
                provider="nvidia",
                usage=ProviderUsage(input_tokens=60, output_tokens=90),
            )
        return ProviderResponse(
            text="From [Source 1], force equals mass times acceleration.",
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=40, output_tokens=20),
        )

    monkeypatch.setattr(JinaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(JinaProvider, "embed_texts", fake_embed)
    monkeypatch.setattr(JinaProvider, "reranker_enabled", property(lambda _self: False))
    monkeypatch.setattr(NvidiaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(NvidiaProvider, "generate", fake_nvidia)

    headers = await _register_onboard(client, "ocr_matrix@example.com")
    created_ids: list[str] = []

    try:
        # 1. Normal text PDF — MUST NOT invoke OCR unnecessarily
        norm_pdf = _make_text_pdf_bytes(
            "Chapter 1: Motion\n\nVelocity is the rate of change of displacement with respect to time."
        )
        r1 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("normal_text.pdf", norm_pdf, "application/pdf")},
        )
        assert r1.status_code == 201, r1.text
        created_ids.append(r1.json()["id"])
        assert r1.json()["status"] == "ready"
        assert r1.json()["ocr_used"] is False
        assert r1.json()["ocr_required"] is False

        # 2. English scanned PDF (tilted 3 deg to exercise deskewing)
        en_img = _make_text_image_bytes(
            [
                "Chapter 2: Newton Laws of Motion",
                "Force equals mass times acceleration.",
                "SI unit of force is the Newton.",
            ],
            fmt="PNG",
            rotate=3.0,
        )
        en_scanned_pdf = _make_scanned_pdf_bytes([en_img])
        r2 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("scanned_en.pdf", en_scanned_pdf, "application/pdf")},
        )
        assert r2.status_code == 201, r2.text
        b2 = r2.json()
        created_ids.append(b2["id"])
        assert b2["status"] == "ready"
        assert b2["ocr_used"] is True
        assert b2["chunk_count"] >= 1
        assert b2["structure_json"].get("ocr_mean_confidence", 0) >= 50.0

        # 3. Hindi scanned PDF (Devanagari rendered via Nirmala.ttc)
        hi_img = _make_text_image_bytes(
            [
                "प्रकाश संश्लेषण",
                "पौधे सूर्य के प्रकाश से भोजन बनाते हैं।",
            ],
            fmt="PNG",
            devanagari=True,
        )
        hi_scanned_pdf = _make_scanned_pdf_bytes([hi_img])
        hi_direct = ocr_image_bytes(hi_img, requested_languages="hin+eng")
        assert hi_direct.word_count >= 2
        assert any("\u0900" <= ch <= "\u097f" for ch in hi_direct.text), f"No Devanagari in: {hi_direct.text!r}"

        r3 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("scanned_hi.pdf", hi_scanned_pdf, "application/pdf")},
        )
        assert r3.status_code == 201, r3.text
        created_ids.append(r3.json()["id"])
        assert r3.json()["status"] == "ready"
        assert r3.json()["ocr_used"] is True

        # 4. JPG textbook page photo
        jpg_bytes = _make_text_image_bytes(
            ["Electricity and Circuits", "Ohms law states voltage equals current times resistance."],
            fmt="JPEG",
        )
        r4 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("textbook_page.jpg", jpg_bytes, "image/jpeg")},
        )
        assert r4.status_code == 201, r4.text
        b4 = r4.json()
        created_ids.append(b4["id"])
        assert b4["status"] == "ready"
        assert b4["ocr_used"] is True
        assert "not yet supported" in (b4["structure_json"].get("visual_note") or "").lower()

        # 5. PNG textbook page photo
        png_bytes = _make_text_image_bytes(
            ["Wave Optics Notes", "Light exhibits interference and diffraction phenomena."],
            fmt="PNG",
        )
        r5 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("notes_page.png", png_bytes, "image/png")},
        )
        assert r5.status_code == 201, r5.text
        created_ids.append(r5.json()["id"])
        assert r5.json()["status"] == "ready"
        assert r5.json()["ocr_used"] is True

        # 6. Corrupted image (valid PNG magic header, broken payload) -> clean failure, never 500
        bad_img = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("corrupt.png", b"\x89PNG\r\n\x1a\nbroken_png_data", "image/png")},
        )
        assert bad_img.status_code in (201, 400)
        if bad_img.status_code == 201:
            created_ids.append(bad_img.json()["id"])
            assert bad_img.json()["status"] == "failed"

        # 7. Corrupted PDF (valid %PDF- header, garbage body) -> clean failure, never 500
        bad_pdf = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("corrupt.pdf", b"%PDF-1.4\nnot_valid_xref_body", "application/pdf")},
        )
        assert bad_pdf.status_code in (201, 400)
        if bad_pdf.status_code == 201:
            created_ids.append(bad_pdf.json()["id"])
            assert bad_pdf.json()["status"] == "failed"

        # 8. Blank white image -> stops honestly at ocr_required, zero chunks
        blank_img = Image.new("RGB", (600, 400), "white")
        bbuf = io.BytesIO()
        blank_img.save(bbuf, format="PNG")
        r8 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("blank_page.png", bbuf.getvalue(), "image/png")},
        )
        assert r8.status_code == 201, r8.text
        created_ids.append(r8.json()["id"])
        assert r8.json()["status"] == "ocr_required"
        assert r8.json()["chunk_count"] == 0

        # 9. Multi-page scanned PDF (2 pages) preserves page numbers
        p1 = _make_text_image_bytes(["Page One: Thermodynamics", "Heat flows from hot to cold."], fmt="PNG")
        p2 = _make_text_image_bytes(["Page Two: Entropy", "Entropy increases in isolated systems."], fmt="PNG")
        multi_pdf = _make_scanned_pdf_bytes([p1, p2])
        r9 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("multi_scanned.pdf", multi_pdf, "application/pdf")},
        )
        assert r9.status_code == 201, r9.text
        b9 = r9.json()
        created_ids.append(b9["id"])
        assert b9["status"] == "ready"
        assert b9["ocr_used"] is True
        assert b9["page_count"] == 2
        assert b9["structure_json"].get("ocr_pages_count") == 2

        # 10. Duplicate upload & retry -> no duplicate records created
        dup = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("scanned_en.pdf", en_scanned_pdf, "application/pdf")},
        )
        assert dup.status_code == 201
        assert dup.json()["is_duplicate"] is True
        assert dup.json()["id"] == b2["id"]

        ret = await client.post(f"/api/v1/teaching/documents/{b2['id']}/retry", headers=headers)
        assert ret.status_code == 200
        assert ret.json()["id"] == b2["id"]
        assert ret.json()["status"] == "ready"

        # 11. Complete OCR -> Jina -> Vector Store -> Lesson -> Follow-Up Q&A flow
        lres = await client.post(
            "/api/v1/teaching/topics/lesson",
            headers=headers,
            json={
                "topic": "Newton Laws of Motion",
                "mode": "basic_overview",
                "language": "en",
                "document_id": b2["id"],
                "answer_source": "hybrid",
            },
        )
        assert lres.status_code == 200, lres.text
        lb = lres.json()
        assert lb["success"] is True
        assert lb["grounded"] is True
        assert lb["data"]["sources"][0]["page_number"] == 1
        assert "nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b" in lb["providers_used"]

        lid = lb["data"]["lesson_id"]
        fres = await client.post(
            f"/api/v1/teaching/lessons/{lid}/messages",
            headers=headers,
            json={"message": "Explain the force formula from my scanned notes", "answer_source": "hybrid", "language": "en"},
        )
        assert fres.status_code == 200, fres.text
        assert fres.json()["success"] is True
        assert fres.json()["grounded"] is True
        assert "[Source 1]" in fres.json()["data"]["teacher_message"]["content"]
    finally:
        for did in created_ids:
            await client.delete(f"/api/v1/teaching/documents/{did}", headers=headers)
