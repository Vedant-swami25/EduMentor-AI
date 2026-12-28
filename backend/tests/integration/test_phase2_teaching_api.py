"""Phase 2 end-to-end integration tests (real D:\\EduMentorAI storage, SQLite metadata,
mocked AI providers — ZERO paid API calls).
"""
from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base_provider import ProviderResponse, ProviderUsage
from app.ai.providers.groq_provider import GroqProvider
from app.ai.providers.jina_provider import EmbeddingResult, JinaProvider
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.core.config import settings
from app.db.models import LearningEvent
from app.db.models.stored_file import StoredFile
from app.db.models.teaching import TeachingDocument
from app.services.storage.local_adapter import LocalStorageAdapter

DIM = 1024


def _unit_vec(index: int) -> list[float]:
    v = [0.0] * DIM
    v[index] = 1.0
    return v


def _sample_lesson_json(title: str) -> str:
    return json.dumps(
        {
            "lesson_title": title,
            "learning_objectives": ["Understand key principles"],
            "prerequisite_knowledge": ["Basic definitions"],
            "introduction": "Structured personalized lesson intro.",
            "main_concepts": [{"title": "Core Concept", "explanation": "Clear explanation."}],
            "step_by_step_explanations": [
                {"step_number": 1, "heading": "Step One", "detail": "Walk through example."}
            ],
            "examples": ["Everyday example"],
            "real_world_applications": ["Practical application"],
            "common_mistakes": ["Common pitfall"],
            "knowledge_check_questions": [
                {
                    "question": "Which concept explains this?",
                    "options": ["Option A", "Option B"],
                    "answer_hint": "Review Core Concept",
                }
            ],
            "summary": ["Key takeaway"],
            "suggested_next_topic": "Next Concept",
        }
    )


def _make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


async def _signup_and_onboard(
    client: AsyncClient, email: str, password: str = "StrongPass123"
) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Test Learner",
            "email": email,
            "password": password,
            "confirm_password": password,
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
    return token


@pytest.mark.asyncio
async def test_phase2_document_pipeline_rag_and_isolation(
    client: AsyncClient, test_session: AsyncSession, monkeypatch
):
    # Ensure D:\EduMentorAI is configured & OCR stays off by default
    assert settings.MISTRAL_OCR_ENABLED is False
    adapter = LocalStorageAdapter(root_path=settings.LOCAL_STORAGE_ROOT)

    # Mock Jina embeddings (1024-dim) and Nemotron completions (zero paid calls)
    async def fake_embed_texts(self, texts: list[str], *, task: str = "retrieval.passage", batch_size: int = 32):
        vecs = []
        for t in texts:
            low = t.lower()
            if "photosynthesis" in low or "chlorophyll" in low:
                vecs.append(_unit_vec(0))
            elif "newton" in low or "gravity" in low:
                vecs.append(_unit_vec(1))
            else:
                vecs.append(_unit_vec(2))
        return EmbeddingResult(
            embeddings=vecs,
            model="jina-embeddings-v5-text-small",
            dimension=DIM,
            task=task,
            usage=ProviderUsage(embedding_tokens=len(texts) * 20),
        )

    async def fake_nvidia_generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 3072,
        json_mode: bool = False,
    ):
        text = _sample_lesson_json("Personalized Lesson") if json_mode else "Grounded answer referencing [Source 1]."
        return ProviderResponse(
            text=text,
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=150, output_tokens=200),
        )

    monkeypatch.setattr(NvidiaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(NvidiaProvider, "generate", fake_nvidia_generate)
    monkeypatch.setattr(JinaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(JinaProvider, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(JinaProvider, "reranker_enabled", property(lambda _self: False))
    monkeypatch.setattr(GroqProvider, "is_configured", property(lambda _self: False))

    token_a = await _signup_and_onboard(client, "phase2_a@example.com")
    token_b = await _signup_and_onboard(client, "phase2_b@example.com")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Unauthorized upload rejected
    unauth = await client.post(
        "/api/v1/teaching/documents",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert unauth.status_code == 401

    # 2. Upload unsafe executable rejected
    bad_ext = await client.post(
        "/api/v1/teaching/documents",
        headers=hdr_a,
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # 3. Upload rich biology PDF to D:\EduMentorAI
    bio_pdf = _make_pdf_bytes(
        "Chapter 1: Life Processes\n\n"
        "Photosynthesis occurs in chloroplasts using chlorophyll to convert "
        "sunlight, carbon dioxide, and water into glucose and oxygen."
    )
    created_paths: list[Path] = []
    doc_a_id = None
    doc_scan_id = None
    try:
        up = await client.post(
            "/api/v1/teaching/documents",
            headers=hdr_a,
            files={"file": ("biology_ch1.pdf", bio_pdf, "application/pdf")},
        )
        assert up.status_code == 201, up.text
        doc_a = up.json()
        doc_a_id = doc_a["id"]
        assert doc_a["status"] == "ready"
        assert doc_a["chunk_count"] >= 1
        assert doc_a["embedded_chunk_count"] == doc_a["chunk_count"]
        assert doc_a["is_duplicate"] is False

        # Verify file physically sits on D: drive & DB uses relative storage_key only
        from uuid import UUID

        td_row = (
            await test_session.execute(
                select(TeachingDocument).where(TeachingDocument.id == UUID(doc_a_id))
            )
        ).scalar_one()
        sf_row = (
            await test_session.execute(
                select(StoredFile).where(StoredFile.id == td_row.stored_file_id)
            )
        ).scalar_one()
        assert not sf_row.storage_key.startswith("D:")
        assert "\\" not in sf_row.storage_key
        _, phys_path = adapter._resolve_key(sf_row.storage_key)
        assert phys_path.exists()
        assert str(phys_path).upper().startswith("D:\\EDUMENTORAI")
        created_paths.append(phys_path)

        # 4. Duplicate upload returns existing record honestly
        dup = await client.post(
            "/api/v1/teaching/documents",
            headers=hdr_a,
            files={"file": ("biology_ch1.pdf", bio_pdf, "application/pdf")},
        )
        assert dup.status_code == 201
        assert dup.json()["is_duplicate"] is True
        assert dup.json()["id"] == doc_a_id

        # 5. Structure endpoint returns detected chapter
        sec_res = await client.get(
            f"/api/v1/teaching/documents/{doc_a_id}/structure", headers=hdr_a
        )
        assert sec_res.status_code == 200
        assert any("Chapter 1" in s["title"] for s in sec_res.json())

        # 6. Scanned blank PDF stops honestly at ocr_required when OCR is disabled
        blank_pdf = _make_pdf_bytes("")
        scan_up = await client.post(
            "/api/v1/teaching/documents",
            headers=hdr_a,
            files={"file": ("scanned_notes.pdf", blank_pdf, "application/pdf")},
        )
        assert scan_up.status_code == 201
        scan_doc = scan_up.json()
        doc_scan_id = scan_doc["id"]
        assert scan_doc["status"] == "ocr_required"
        assert scan_doc["ocr_required"] is True
        assert scan_doc["ocr_used"] is False
        assert any(
            k in (scan_doc["error_message"] or "").lower()
            for k in ("blank", "no readable text", "no ocr service")
        )

        # 7. Cross-student isolation: Student B cannot inspect or delete Student A's doc
        b_get = await client.get(f"/api/v1/teaching/documents/{doc_a_id}", headers=hdr_b)
        assert b_get.status_code == 404
        b_del = await client.delete(f"/api/v1/teaching/documents/{doc_a_id}", headers=hdr_b)
        assert b_del.status_code == 404

        # 8. RAG Q&A grounded in Student A's PDF
        qa_hit = await client.post(
            "/api/v1/teaching/questions",
            headers=hdr_a,
            json={
                "question": "How does photosynthesis work with chlorophyll?",
                "answer_source": "document_only",
                "document_ids": [doc_a_id],
                "language": "en",
            },
        )
        assert qa_hit.status_code == 200, qa_hit.text
        hit_body = qa_hit.json()
        assert hit_body["success"] is True
        assert hit_body["grounded"] is True
        assert len(hit_body["data"]["sources"]) == 1
        assert hit_body["data"]["sources"][0]["page_number"] == 1
        assert "nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b" in hit_body["providers_used"]

        # 9. Student B querying document_only sees zero chunks from Student A!
        qa_b = await client.post(
            "/api/v1/teaching/questions",
            headers=hdr_b,
            json={
                "question": "How does photosynthesis work?",
                "answer_source": "document_only",
                "document_ids": [doc_a_id],
                "language": "en",
            },
        )
        assert qa_b.status_code == 200
        assert qa_b.json()["grounded"] is False
        assert qa_b.json()["data"]["sources"] == []
        assert "does not contain enough" in qa_b.json()["data"]["answer"]

        # 10. All 3 learning modes + 3 languages + mark complete
        for mode, lang in [
            ("basic_overview", "en"),
            ("for_exam", "hi"),
            ("topic_mastery", "hinglish"),
        ]:
            lres = await client.post(
                "/api/v1/teaching/topics/lesson",
                headers=hdr_a,
                json={
                    "topic": "Photosynthesis",
                    "mode": mode,
                    "language": lang,
                    "document_id": doc_a_id if mode == "basic_overview" else None,
                    "answer_source": "hybrid" if mode == "basic_overview" else "general_knowledge",
                    "exam_details": "ICSE 10 board" if mode == "for_exam" else None,
                },
            )
            assert lres.status_code == 200, lres.text
            lb = lres.json()
            assert lb["success"] is True
            assert lb["data"]["lesson"]["lesson_title"] == "Personalized Lesson"
            if mode == "basic_overview":
                lesson_id = lb["data"]["lesson_id"]
                assert lb["grounded"] is True
                comp = await client.post(
                    f"/api/v1/teaching/lessons/{lesson_id}/complete", headers=hdr_a
                )
                assert comp.status_code == 200
                assert comp.json()["completed"] is True

        # 11. Provider status & usage summary endpoints
        pstat = await client.get("/api/v1/teaching/providers/status", headers=hdr_a)
        assert pstat.status_code == 200
        assert pstat.json()["primary_brain"] == "nvidia/nemotron-3.5-super-vl-120b-a12b"
        assert pstat.json()["providers"]["groq"]["status"] == "NOT_CONFIGURED"

        usage = await client.get("/api/v1/teaching/usage/summary", headers=hdr_a)
        assert usage.status_code == 200
        assert usage.json()["request_count"] >= 4
        assert usage.json()["is_estimate"] is True

        # 12. Verify learning events were persisted
        ev_rows = (
            await test_session.execute(select(LearningEvent.event_type))
        ).scalars().all()
        for expected in (
            "document_uploaded",
            "document_processed",
            "document_ocr_required",
            "rag_retrieval_performed",
            "lesson_requested",
            "lesson_generated",
            "lesson_completed",
        ):
            assert expected in ev_rows
    finally:
        # Clean up any created test documents on D:\EduMentorAI
        if doc_a_id:
            await client.delete(f"/api/v1/teaching/documents/{doc_a_id}", headers=hdr_a)
        if doc_scan_id:
            await client.delete(f"/api/v1/teaching/documents/{doc_scan_id}", headers=hdr_a)
        for p in created_paths:
            assert not p.exists()
