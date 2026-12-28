"""Comprehensive bug-fix tests for upload validation, Windows MIME quirks,
DOCX/image/PPTX processing, embedding resilience, stale duplicate recovery,
storage outage handling, and provider failure paths (ZERO paid calls).
"""
from __future__ import annotations

import io
from pathlib import Path
from uuid import UUID

import pytest
from docx import Document as DocxDocument
from httpx import AsyncClient
from PIL import Image
from pptx import Presentation
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base_provider import (
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.ai.providers.jina_provider import JinaProvider
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.core.config import settings
from app.db.models.stored_file import StoredFile
from app.db.models.teaching import TeachingDocument
from app.services.storage.local_adapter import LocalStorageAdapter


def _make_docx_bytes() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Newton's Laws of Motion", level=1)
    doc.add_paragraph(
        "Newton's first law states that an object remains at rest or in uniform motion "
        "unless acted upon by an external unbalanced force."
    )
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pptx_bytes() -> bytes:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Wave Optics"
    slide.placeholders[1].text = "Interference and diffraction demonstrate the wave nature of light."
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (64, 64), color=(30, 64, 175))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


async def _register_user(client: AsyncClient, email: str) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Upload Tester",
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    ob = await client.post(
        "/api/v1/students/profile",
        headers={"Authorization": f"Bearer {token}"},
        json={"education_level": "others"},
    )
    assert ob.status_code == 201, ob.text
    return token


@pytest.mark.asyncio
async def test_docx_pptx_txt_image_upload_and_windows_octet_stream_mime(
    client: AsyncClient, test_session: AsyncSession, monkeypatch
):
    monkeypatch.setattr(JinaProvider, "is_configured", property(lambda _self: False))
    token = await _register_user(client, "upload_formats@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    adapter = LocalStorageAdapter(root_path=settings.LOCAL_STORAGE_ROOT)
    created_ids: list[str] = []

    try:
        # 1. DOCX sent as application/octet-stream (Windows browser quirk)
        docx_res = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("laws.docx", _make_docx_bytes(), "application/octet-stream")},
        )
        assert docx_res.status_code == 201, docx_res.text
        docx_body = docx_res.json()
        created_ids.append(docx_body["id"])
        assert docx_body["mime_type"] == (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        assert docx_body["status"] == "ready"
        assert docx_body["chunk_count"] >= 1

        # 2. PPTX sent with empty/octet-stream MIME
        pptx_res = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("optics.pptx", _make_pptx_bytes(), "application/octet-stream")},
        )
        assert pptx_res.status_code == 201, pptx_res.text
        pptx_body = pptx_res.json()
        created_ids.append(pptx_body["id"])
        assert pptx_body["mime_type"] == (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )
        assert pptx_body["status"] == "ready"
        assert pptx_body["chunk_count"] >= 1

        # 3. TXT with real text succeeds; whitespace-only TXT reports no extractable text
        txt_res = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("notes.txt", b"Force equals mass times acceleration.", "application/octet-stream")},
        )
        assert txt_res.status_code == 201, txt_res.text
        created_ids.append(txt_res.json()["id"])
        assert txt_res.json()["status"] == "ready"
        assert txt_res.json()["chunk_count"] == 1

        empty_txt = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("blank.txt", b"   \n\t  ", "text/plain")},
        )
        assert empty_txt.status_code == 201, empty_txt.text
        created_ids.append(empty_txt.json()["id"])
        # Blank text triggers ocr_required or clear no-text notice (never silently fakes chunks)
        assert empty_txt.json()["chunk_count"] == 0

        # 4. PNG image stops honestly at ocr_required (no paid OCR called)
        img_res = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("diagram.png", _make_png_bytes(), "image/png")},
        )
        assert img_res.status_code == 201, img_res.text
        img_body = img_res.json()
        created_ids.append(img_body["id"])
        assert img_body["status"] == "ocr_required"
        assert img_body["ocr_required"] is True
        assert img_body["ocr_used"] is False

        # 5. Spoofed executable renamed to .pdf MUST be rejected
        spoof = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("fake.pdf", b"MZ\x90\x00not_a_pdf", "application/pdf")},
        )
        assert spoof.status_code == 400
        assert "not allowed" in spoof.json()["detail"].lower()

        # 6. Fake non-PDF content with .pdf extension MUST be rejected
        bad_pdf = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("corrupt.pdf", b"hello plain text", "application/pdf")},
        )
        assert bad_pdf.status_code == 400

        # 7. Unsupported extension rejected
        bad_ext = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("archive.zip", b"PK\x03\x04test", "application/zip")},
        )
        assert bad_ext.status_code == 400

        # Verify physical file exists on D:\EduMentorAI for the DOCX
        td = (
            await test_session.execute(
                select(TeachingDocument).where(TeachingDocument.id == UUID(docx_body["id"]))
            )
        ).scalar_one()
        sf = (
            await test_session.execute(
                select(StoredFile).where(StoredFile.id == td.stored_file_id)
            )
        ).scalar_one()
        _, path = adapter._resolve_key(sf.storage_key)
        assert Path(path).exists()
        assert str(path).upper().startswith("D:\\EDUMENTORAI")
    finally:
        for doc_id in created_ids:
            await client.delete(f"/api/v1/teaching/documents/{doc_id}", headers=headers)


@pytest.mark.asyncio
async def test_embedding_429_preserves_chunks_and_stale_duplicate_recovers(
    client: AsyncClient, test_session: AsyncSession, monkeypatch
):
    async def rate_limited_embed(self, texts: list[str], *, task: str = "retrieval.passage", batch_size: int = 32):
        raise ProviderRateLimitError("jina", "Rate limit exceeded (HTTP 429).", status_code=429)

    monkeypatch.setattr(JinaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(JinaProvider, "embed_texts", rate_limited_embed)

    token = await _register_user(client, "resilience@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    sample_bytes = b"Thermodynamics deals with heat, work, and energy transfer."
    created_ids: list[str] = []

    try:
        # 1. Embedding 429 must NOT discard extracted text/chunks!
        res = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("thermo.txt", sample_bytes, "text/plain")},
        )
        assert res.status_code == 201, res.text
        body = res.json()
        created_ids.append(body["id"])
        assert body["status"] == "ready"
        assert body["chunk_count"] == 1
        assert body["embedded_chunk_count"] == 0
        assert "rate-limited" in (body["error_message"] or "").lower()

        # 2. Simulate deleted backing StoredFile -> duplicate upload must recover cleanly (no 500)
        td = (
            await test_session.execute(
                select(TeachingDocument).where(TeachingDocument.id == UUID(body["id"]))
            )
        ).scalar_one()
        sf = (
            await test_session.execute(
                select(StoredFile).where(StoredFile.id == td.stored_file_id)
            )
        ).scalar_one()
        sf.availability_status = "deleted"
        await test_session.flush()

        res2 = await client.post(
            "/api/v1/teaching/documents",
            headers=headers,
            files={"file": ("thermo.txt", sample_bytes, "text/plain")},
        )
        assert res2.status_code == 201, res2.text
        body2 = res2.json()
        assert body2["id"] != body["id"]
        created_ids.append(body2["id"])
        created_ids.remove(body["id"])
    finally:
        for doc_id in created_ids:
            await client.delete(f"/api/v1/teaching/documents/{doc_id}", headers=headers)


@pytest.mark.asyncio
async def test_storage_outage_returns_503_and_provider_errors_honest(
    client: AsyncClient, monkeypatch
):
    token = await _register_user(client, "errors@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Storage OSError returns HTTP 503 with student-safe message
    async def broken_upload(self, key, file, content_type, metadata=None):
        raise OSError("Disk full or disconnected")

    monkeypatch.setattr(LocalStorageAdapter, "upload_file", broken_upload)
    outage = await client.post(
        "/api/v1/teaching/documents",
        headers=headers,
        files={"file": ("notes.txt", b"sample content", "text/plain")},
    )
    assert outage.status_code == 503
    assert "temporarily unavailable" in outage.json()["detail"].lower()

    # 2. Missing NVIDIA credentials -> honest NOT_CONFIGURED
    async def missing_key(self, *args, **kwargs):
        raise ProviderNotConfiguredError("nvidia", "NVIDIA_API_KEY is not configured.")

    monkeypatch.setattr(NvidiaProvider, "generate", missing_key)
    r_missing = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=headers,
        json={"topic": "Gravity", "mode": "basic_overview", "language": "en", "answer_source": "general_knowledge"},
    )
    assert r_missing.status_code == 200
    assert r_missing.json()["success"] is False
    assert r_missing.json()["error_code"] == "NOT_CONFIGURED"

    # 3. Provider timeout -> honest PROVIDER_TIMEOUT
    async def timed_out(self, *args, **kwargs):
        raise ProviderTimeoutError("nvidia", "Request timed out.")

    monkeypatch.setattr(NvidiaProvider, "generate", timed_out)
    r_timeout = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=headers,
        json={"topic": "Gravity", "mode": "for_exam", "language": "en", "answer_source": "general_knowledge"},
    )
    assert r_timeout.status_code == 200
    assert r_timeout.json()["success"] is False
    assert r_timeout.json()["error_code"] == "PROVIDER_TIMEOUT"

    # 4. Provider 429 -> honest RATE_LIMIT_EXCEEDED
    async def rate_lim(self, *args, **kwargs):
        raise ProviderRateLimitError("nvidia", "Rate limit exceeded (HTTP 429).", status_code=429)

    monkeypatch.setattr(NvidiaProvider, "generate", rate_lim)
    r_429 = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=headers,
        json={"topic": "Gravity", "mode": "topic_mastery", "language": "en", "answer_source": "general_knowledge"},
    )
    assert r_429.status_code == 200
    assert r_429.json()["success"] is False
    assert r_429.json()["error_code"] == "RATE_LIMIT_EXCEEDED"

    # 5. Provider 404 -> honest PROVIDER_ACCESS_DENIED
    from app.ai.providers.base_provider import ProviderError, ProviderResponse, ProviderUsage

    async def access_404(self, *args, **kwargs):
        raise ProviderError(
            "nvidia",
            "Request rejected by provider (HTTP 404).",
            status_code=404,
            internal_detail="Function 'abc': Not found for account '<REDACTED_ACCOUNT>'",
        )

    monkeypatch.setattr(NvidiaProvider, "generate", access_404)
    r_404 = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=headers,
        json={"topic": "Gravity", "mode": "basic_overview", "language": "en", "answer_source": "general_knowledge"},
    )
    assert r_404.status_code == 200
    assert r_404.json()["success"] is False
    assert r_404.json()["error_code"] == "PROVIDER_ACCESS_DENIED"
    assert "REDACTED_ACCOUNT" not in (r_404.json()["error"] or "")

    # 6. Invalid non-JSON AI response -> INVALID_AI_RESPONSE
    async def bad_json(self, *args, **kwargs):
        return ProviderResponse(
            text="Sure! Here is a non-JSON explanation.",
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=10, output_tokens=10),
        )

    monkeypatch.setattr(NvidiaProvider, "generate", bad_json)
    r_bad_json = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=headers,
        json={"topic": "Gravity", "mode": "basic_overview", "language": "hi", "answer_source": "general_knowledge"},
    )
    assert r_bad_json.status_code == 200
    assert r_bad_json.json()["success"] is False
    assert r_bad_json.json()["error_code"] == "INVALID_AI_RESPONSE"

    # 7. Valid JSON missing required lesson schema fields -> LESSON_VALIDATION_ERROR
    async def incomplete_json(self, *args, **kwargs):
        return ProviderResponse(
            text='{"lesson_title": "Incomplete"}',
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=10, output_tokens=10),
        )

    monkeypatch.setattr(NvidiaProvider, "generate", incomplete_json)
    r_schema = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=headers,
        json={"topic": "Gravity", "mode": "basic_overview", "language": "hinglish", "answer_source": "general_knowledge"},
    )
    assert r_schema.status_code == 200
    assert r_schema.json()["success"] is False
    assert r_schema.json()["error_code"] == "LESSON_VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_nul_bytes_stripped_and_garbled_font_pdf_flagged(
    client: AsyncClient, monkeypatch
):
    from app.ai.documents.document_parser import (
        ExtractedPage,
        _clean_tables,
        _strip_nul,
        extract_text_local,
        is_garbled_font_text,
    )

    assert _strip_nul("Hello\x00World\x00!") == "HelloWorld!"
    assert _clean_tables([{"rows": [["A\x001", "B\x002"]]}]) == [{"rows": [["A1", "B2"]]}]
    assert extract_text_local(b"Newton\x00s First Law")[0].text == "Newtons First Law"
    assert is_garbled_font_text("\u2736\n\u2747\u25a0\u2701\u2702\u2701\u2704\u260e" * 8) is True
    assert is_garbled_font_text("Chapter 1: Photosynthesis converts sunlight into glucose.") is False

    monkeypatch.setattr(JinaProvider, "is_configured", property(lambda _self: False))
    token = await _register_user(client, "nul_garbled@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Raw binary NUL inside a .txt upload is properly rejected (400)
    raw_nul_txt = await client.post(
        "/api/v1/teaching/documents",
        headers=headers,
        files={"file": ("binary_fake.txt", b"Newton\x00s First Law", "text/plain")},
    )
    assert raw_nul_txt.status_code == 400
    assert "binary" in raw_nul_txt.json()["detail"].lower()

    # Extracted PDF text containing NUL bytes (valid PDF header) persists cleanly
    def fake_pdf_with_nul(_data, _mime, _fn):
        return [
            ExtractedPage(
                page_number=1,
                text=_strip_nul("Chapter 1: Laws\n\nForce equals\x00 mass times acceleration clearly."),
                extraction_method="pymupdf",
                tables=_clean_tables([{"rows": [["Symbol\x00", "Unit"], ["F", "N\x00"]]}]),
            )
        ]

    monkeypatch.setattr(
        "app.ai.documents.document_processor.parse_document_locally", fake_pdf_with_nul
    )
    nul_pdf = await client.post(
        "/api/v1/teaching/documents",
        headers=headers,
        files={"file": ("nul_emitted.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\n", "application/pdf")},
    )
    assert nul_pdf.status_code == 201, nul_pdf.text
    assert nul_pdf.json()["status"] == "ready"
    await client.delete(f"/api/v1/teaching/documents/{nul_pdf.json()['id']}", headers=headers)

    # Garbled ToUnicode-missing PDF stops honestly at ocr_required (no garbage chunks)
    def fake_garbled_parse(_data, _mime, _fn):
        return [
            ExtractedPage(
                page_number=1,
                text="\u2736\n\x00\u2747\u25a0\u2701\u2702\u2701\u2704\u260e" * 10,
                extraction_method="pymupdf",
            )
        ]

    monkeypatch.setattr(
        "app.ai.documents.document_processor.parse_document_locally", fake_garbled_parse
    )
    garb_up = await client.post(
        "/api/v1/teaching/documents",
        headers=headers,
        files={"file": ("cid_garbled.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\n", "application/pdf")},
    )
    assert garb_up.status_code == 201, garb_up.text
    assert garb_up.json()["status"] == "ocr_required"
    assert "font encoding" in (garb_up.json()["error_message"] or "").lower()
    await client.delete(f"/api/v1/teaching/documents/{garb_up.json()['id']}", headers=headers)


@pytest.mark.asyncio
async def test_lesson_db_persistence_failure_returns_categorized_error(
    client: AsyncClient, test_session: AsyncSession, monkeypatch
):
    import json
    from unittest.mock import patch

    from sqlalchemy.exc import OperationalError

    from app.ai.providers.base_provider import ProviderResponse, ProviderUsage

    token = await _register_user(client, "db_persist_fail@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    valid_json = json.dumps(
        {
            "lesson_title": "Test Lesson",
            "learning_objectives": ["Learn basics"],
            "prerequisite_knowledge": [],
            "introduction": "Intro.",
            "main_concepts": [{"title": "C1", "explanation": "Exp."}],
            "step_by_step_explanations": [],
            "examples": [],
            "real_world_applications": [],
            "common_mistakes": [],
            "knowledge_check_questions": [],
            "summary": ["Sum."],
            "suggested_next_topic": "Next",
        }
    )

    async def ok_gen(self, *args, **kwargs):
        return ProviderResponse(
            text=valid_json,
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=10, output_tokens=20),
        )

    monkeypatch.setattr(NvidiaProvider, "generate", ok_gen)

    # Trigger SQLAlchemyError specifically when persisting TeachingLesson (after UsageTracker.record)
    real_flush = AsyncSession.flush
    call_idx = 0

    async def fail_lesson_flush(self_sess, *args, **kwargs):
        nonlocal call_idx
        call_idx += 1
        # Fail on flush containing a TeachingLesson
        from app.db.models.teaching import TeachingLesson

        if any(isinstance(obj, TeachingLesson) for obj in self_sess.new):
            raise OperationalError("INSERT", {}, Exception("simulated db failure"))
        return await real_flush(self_sess, *args, **kwargs)

    with patch.object(AsyncSession, "flush", fail_lesson_flush):
        res = await client.post(
            "/api/v1/teaching/topics/lesson",
            headers=headers,
            json={"topic": "Gravity", "mode": "basic_overview", "language": "en", "answer_source": "general_knowledge"},
        )
    assert res.status_code == 200
    assert res.json()["success"] is False
    assert res.json()["error_code"] == "DATABASE_PERSISTENCE_ERROR"
