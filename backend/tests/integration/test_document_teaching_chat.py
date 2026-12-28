"""Integration & unit tests for Document-Based Teaching, richer structure summaries,
teaching-first lesson schema, follow-up intent detection, and persistent
lesson conversation chat (mocked AI providers — ZERO paid calls).
"""
from __future__ import annotations

import json
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.documents.document_parser import ExtractedPage
from app.ai.documents.document_structure import (
    detect_document_structure,
    summarize_structure,
)
from app.ai.providers.base_provider import (
    ProviderError,
    ProviderRateLimitError,
    ProviderResponse,
    ProviderTimeoutError,
    ProviderUsage,
)
from app.ai.providers.jina_provider import EmbeddingResult, JinaProvider
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.ai.teaching.lesson_planner import StructuredLesson, detect_followup_intent
from app.db.models.teaching import LessonMessage

DIM = 1024


def _unit_vec(idx: int) -> list[float]:
    v = [0.0] * DIM
    v[idx] = 1.0
    return v


def _rich_lesson_json(title: str = "Percentage Basics") -> str:
    return json.dumps(
        {
            "lesson_title": title,
            "learning_objectives": ["Understand percentage as parts per hundred"],
            "prerequisite_knowledge": ["Fractions and decimals"],
            "introduction": "Percentages let us compare ratios out of 100.",
            "simple_explanation": "Think of a pizza cut into 100 equal slices.",
            "detailed_explanation": "Percent means per hundred; x% equals x/100.",
            "definitions": ["Percentage: a fraction with denominator 100."],
            "formulas": ["Percentage = (Part / Whole) * 100"],
            "main_concepts": [{"title": "Base Value", "explanation": "Always divide by the original whole."}],
            "step_by_step_explanations": [
                {"step_number": 1, "heading": "Set up fraction", "detail": "Write part over whole."}
            ],
            "examples": ["20 out of 50 marks = (20/50) * 100 = 40%."],
            "real_world_applications": ["Exam scores and shopping discounts."],
            "common_mistakes": ["Dividing by the new value instead of the original."],
            "important_points": ["100% represents the complete whole."],
            "knowledge_check_questions": [
                {"question": "What is 25% of 200?", "options": ["25", "50"], "answer_hint": "One quarter"}
            ],
            "summary": ["Percentage expresses a ratio out of 100."],
            "suggested_next_topic": "Profit and Loss",
        }
    )


async def _register_onboard(client: AsyncClient, email: str) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Chat Learner",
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


def test_summarize_structure_and_no_invented_content():
    pages = [
        ExtractedPage(
            page_number=1,
            text=(
                "Chapter 1: Percentage\n"
                "1.1 Introduction to Percentage\n"
                "Definition: Percentage is a ratio per hundred.\n"
                "P = (Part / Whole) * 100\n"
                "Example 1: Find 20% of 150.\n"
                "Exercise 1\n"
            ),
            extraction_method="text",
            tables=[{"rows": [["Fraction", "Percent"], ["1/2", "50%"]]}],
        )
    ]
    sections = detect_document_structure(pages)
    summary = summarize_structure(sections, pages)

    assert summary["chapters"] == ["Chapter 1: Percentage"]
    assert "1.1 Introduction to Percentage" in summary["topics"]
    assert summary["definitions_count"] == 1
    assert summary["formulas_count"] == 1
    assert summary["examples_count"] == 1
    assert summary["tables_count"] == 1
    assert summary["sections_count"] == len(sections)

    # Empty document produces zero counts — never invents headings
    empty_summary = summarize_structure([], [])
    assert empty_summary["chapters"] == []
    assert empty_summary["topics"] == []
    assert empty_summary["definitions_count"] == 0
    assert empty_summary["tables_count"] == 0


def test_detect_followup_intent_variants():
    assert detect_followup_intent("I still don't understand, explain again") == "simpler_explanation"
    assert detect_followup_intent("Mujhe samajh nahi aaya") == "simpler_explanation"
    assert detect_followup_intent("Can you summarize this in short?") == "summary_request"
    assert detect_followup_intent("Give me one practice question please") == "practice_question"
    assert detect_followup_intent("Show a real-world example") == "example_request"
    assert detect_followup_intent("Why do we divide by original price?") == "doubt"


def test_structured_lesson_backward_compatibility_and_teaching_first_fields():
    # Legacy minimal JSON (missing new optional fields) still validates cleanly
    legacy = StructuredLesson.model_validate(
        {
            "lesson_title": "Legacy Lesson",
            "learning_objectives": ["Obj"],
            "introduction": "Intro",
            "main_concepts": [{"title": "C1", "explanation": "Exp"}],
            "summary": ["Sum"],
            "suggested_next_topic": "Next",
        }
    )
    assert legacy.simple_explanation == ""
    assert legacy.detailed_explanation == ""
    assert legacy.definitions == []
    assert legacy.formulas == []
    assert legacy.important_points == []

    # Rich teaching-first JSON preserves all fields
    rich = StructuredLesson.model_validate_json(_rich_lesson_json())
    assert "pizza" in rich.simple_explanation
    assert len(rich.definitions) == 1
    assert len(rich.formulas) == 1
    assert len(rich.important_points) == 1


@pytest.mark.asyncio
async def test_lesson_followup_chat_citations_history_isolation_and_error_preservation(
    client: AsyncClient, test_session: AsyncSession, monkeypatch
):
    captured_prompts: list[tuple[str, str]] = []

    async def fake_embed(self, texts: list[str], *, task: str = "retrieval.passage", batch_size: int = 32):
        vecs = [_unit_vec(0) if "percentage" in t.lower() else _unit_vec(1) for t in texts]
        return EmbeddingResult(
            embeddings=vecs,
            model="jina-embeddings-v5-text-small",
            dimension=DIM,
            task=task,
            usage=ProviderUsage(embedding_tokens=16 * len(texts)),
        )

    async def fake_nvidia(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 3072,
        json_mode: bool = False,
    ):
        captured_prompts.append((system_prompt or "", prompt))
        if json_mode:
            return ProviderResponse(
                text=_rich_lesson_json(),
                model="nvidia/nemotron-3.5-super-vl-120b-a12b",
                provider="nvidia",
                usage=ProviderUsage(input_tokens=100, output_tokens=200),
            )
        return ProviderResponse(
            text="From [Source 1], percentage means per hundred. Supplementary example: 10% of 50 is 5.",
            model="nvidia/nemotron-3-ultra-550b-a55b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=80, output_tokens=60),
        )

    monkeypatch.setattr(JinaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(JinaProvider, "embed_texts", fake_embed)
    monkeypatch.setattr(JinaProvider, "reranker_enabled", property(lambda _self: False))
    monkeypatch.setattr(NvidiaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(NvidiaProvider, "generate", fake_nvidia)

    token_a = await _register_onboard(client, "docchat_a@example.com")
    token_b = await _register_onboard(client, "docchat_b@example.com")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    doc_id = None
    try:
        # 1. Upload document with headings/definition/formula/example
        content = (
            b"Chapter 1: Percentage\n"
            b"Definition: Percentage is a fraction out of 100.\n"
            b"Percentage = (Part / Whole) * 100\n"
            b"Example 1: 20 out of 100 equals 20%.\n"
        )
        up = await client.post(
            "/api/v1/teaching/documents",
            headers=hdr_a,
            files={"file": ("percentage_notes.txt", content, "text/plain")},
        )
        assert up.status_code == 201, up.text
        doc_body = up.json()
        doc_id = doc_body["id"]
        assert doc_body["status"] == "ready"
        assert doc_body["structure_json"]["chapters"] == ["Chapter 1: Percentage"]
        assert doc_body["structure_json"]["definitions_count"] == 1
        assert doc_body["structure_json"]["formulas_count"] == 1
        assert doc_body["structure_json"]["examples_count"] == 1

        # 2. Generate teaching-first lesson grounded in uploaded doc
        lres = await client.post(
            "/api/v1/teaching/topics/lesson",
            headers=hdr_a,
            json={
                "topic": "Percentage",
                "mode": "topic_mastery",
                "language": "en",
                "document_id": doc_id,
                "answer_source": "hybrid",
            },
        )
        assert lres.status_code == 200, lres.text
        lbody = lres.json()
        assert lbody["success"] is True
        assert lbody["grounded"] is True
        assert "TEACH FIRST" in captured_prompts[-1][0]
        assert lbody["data"]["lesson"]["simple_explanation"]
        assert lbody["data"]["lesson"]["formulas"]
        lesson_id = lbody["data"]["lesson_id"]

        # 3. Cross-student isolation: Student B cannot list or send messages
        b_list = await client.get(
            f"/api/v1/teaching/lessons/{lesson_id}/messages", headers=hdr_b
        )
        assert b_list.status_code == 404
        b_post = await client.post(
            f"/api/v1/teaching/lessons/{lesson_id}/messages",
            headers=hdr_b,
            json={"message": "Explain percentage", "answer_source": "hybrid", "language": "en"},
        )
        assert b_post.status_code == 404

        # 4. First follow-up message (grounded RAG reply with citations)
        m1 = await client.post(
            f"/api/v1/teaching/lessons/{lesson_id}/messages",
            headers=hdr_a,
            json={
                "message": "I don't understand percentage, explain in simpler words",
                "answer_source": "hybrid",
                "language": "en",
            },
        )
        assert m1.status_code == 200, m1.text
        m1_body = m1.json()
        assert m1_body["success"] is True
        assert m1_body["grounded"] is True
        tmsg = m1_body["data"]["teacher_message"]
        assert tmsg["intent"] == "simpler_explanation"
        assert "[Source 1]" in tmsg["content"]
        assert len(tmsg["sources_json"]) == 1

        # 5. Second follow-up receives recent conversation history in prompt
        m2 = await client.post(
            f"/api/v1/teaching/lessons/{lesson_id}/messages",
            headers=hdr_a,
            json={
                "message": "Give me a real-world example of percentage",
                "answer_source": "hybrid",
                "language": "en",
            },
        )
        assert m2.status_code == 200
        assert m2.json()["success"] is True
        assert "RECENT CONVERSATION" in captured_prompts[-1][1]
        assert "explain in simpler words" in captured_prompts[-1][1]

        # 6. document_only with unmatched query answers honestly without calling NVIDIA
        calls_before = len(captured_prompts)
        m_miss = await client.post(
            f"/api/v1/teaching/lessons/{lesson_id}/messages",
            headers=hdr_a,
            json={
                "message": "Explain photosynthesis reactions",
                "answer_source": "document_only",
                "language": "en",
            },
        )
        assert m_miss.status_code == 200
        assert m_miss.json()["success"] is True
        assert m_miss.json()["grounded"] is False
        assert "does not contain enough" in m_miss.json()["data"]["teacher_message"]["content"]
        assert len(captured_prompts) == calls_before

        # 7. Provider failures preserve the student message with categorized error_code
        error_cases = [
            (
                ProviderError("nvidia", "Rejected (HTTP 404).", status_code=404, internal_detail="acct"),
                "PROVIDER_ACCESS_DENIED",
                "My 404 preserved question",
            ),
            (
                ProviderRateLimitError("nvidia", "Rate limit (HTTP 429).", status_code=429),
                "RATE_LIMIT_EXCEEDED",
                "My 429 preserved question",
            ),
            (
                ProviderTimeoutError("nvidia", "Timed out."),
                "PROVIDER_TIMEOUT",
                "My timeout preserved question",
            ),
        ]
        for exc, expected_code, q_text in error_cases:
            async def _fail(self, *args, _exc=exc, **kwargs):
                raise _exc

            monkeypatch.setattr(NvidiaProvider, "generate", _fail)
            mf = await client.post(
                f"/api/v1/teaching/lessons/{lesson_id}/messages",
                headers=hdr_a,
                json={"message": q_text, "answer_source": "hybrid", "language": "en"},
            )
            assert mf.status_code == 200
            assert mf.json()["success"] is False
            assert mf.json()["error_code"] == expected_code
            saved_id = mf.json()["data"]["student_message_id"]
            row = (
                await test_session.execute(
                    select(LessonMessage).where(LessonMessage.id == UUID(saved_id))
                )
            ).scalar_one()
            assert row.content == q_text
            assert row.error_code == expected_code

        # 8. Invalid empty AI response -> INVALID_AI_RESPONSE and question still preserved
        async def _empty(self, *args, **kwargs):
            return ProviderResponse(
                text="   ",
                model="nvidia/nemotron-3.5-super-vl-120b-a12b",
                provider="nvidia",
                usage=ProviderUsage(input_tokens=5, output_tokens=0),
            )

        monkeypatch.setattr(NvidiaProvider, "generate", _empty)
        me = await client.post(
            f"/api/v1/teaching/lessons/{lesson_id}/messages",
            headers=hdr_a,
            json={"message": "My empty reply question", "answer_source": "hybrid", "language": "en"},
        )
        assert me.status_code == 200
        assert me.json()["success"] is False
        assert me.json()["error_code"] == "INVALID_AI_RESPONSE"

        # 9. Listing messages returns full history in order
        listed = await client.get(
            f"/api/v1/teaching/lessons/{lesson_id}/messages", headers=hdr_a
        )
        assert listed.status_code == 200
        contents = [r["content"] for r in listed.json()]
        assert "My 404 preserved question" in contents
        assert "My empty reply question" in contents
    finally:
        if doc_id:
            await client.delete(f"/api/v1/teaching/documents/{doc_id}", headers=hdr_a)
