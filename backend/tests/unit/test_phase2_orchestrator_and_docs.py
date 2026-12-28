"""Phase 2 unit tests: Document parsing/classification/structure/chunking,
Orchestrator routing, provider reliability (retry/429/timeout/missing keys),
usage budget protection, and strict StructuredLesson validation.

Uses zero live/paid AI API calls.
"""
from __future__ import annotations

import io
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest
from PIL import Image

from app.ai.documents.document_chunker import chunk_document, compute_chunk_hash
from app.ai.documents.document_classifier import DocumentClassifier
from app.ai.documents.document_parser import (
    ExtractedPage,
    parse_document_locally,
)
from app.ai.documents.document_structure import detect_document_structure
from app.ai.orchestrator.response_validator import ResponseValidator
from app.ai.orchestrator.router import OrchestratorRouter
from app.ai.orchestrator.task_classifier import TaskClassifier, TaskType
from app.ai.orchestrator.usage_tracker import UsageTracker, estimate_cost_usd
from app.ai.providers.base_provider import (
    ProviderError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUsage,
    UsageBudgetExceededError,
    execute_with_retry,
    extract_json_object,
)
from app.ai.providers.groq_provider import GroqProvider
from app.ai.providers.jina_provider import JinaProvider, RerankItem, RerankResult
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.ai.rag.citation_service import build_citations_and_context
from app.ai.rag.reranker import rerank_chunks, rerank_chunks_with_jina
from app.ai.rag.vector_store import RetrievedChunk, cosine_similarity
from app.ai.teaching.lesson_planner import StructuredLesson
from app.core.config import settings

# ─── Document Parsing Helpers ──────────────────────────

def _make_text_pdf_bytes(text: str) -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_blank_pdf_bytes() -> bytes:
    import fitz

    doc = fitz.open()
    doc.new_page()  # scanned/blank page with 0 text chars
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_docx_bytes() -> bytes:
    from docx import Document

    doc = Document()
    doc.add_heading("Chapter 1: Photosynthesis", level=1)
    doc.add_paragraph("Plants convert light energy into chemical energy using chlorophyll.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Input"
    table.cell(0, 1).text = "Output"
    table.cell(1, 0).text = "CO2 + H2O"
    table.cell(1, 1).text = "Glucose + O2"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pptx_bytes() -> bytes:
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Newton's Second Law"
    slide.placeholders[1].text = "Force equals mass times acceleration. F = m * a."
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (64, 48), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ─── Document Pipeline Tests ───────────────────────────

def test_parse_pdf_docx_pptx_txt_and_image_locally():
    pdf_text = (
        "Chapter 1: Life Processes\n\n"
        "Nutrition is the process by which living organisms obtain and utilize food "
        "for energy, growth, and repair of tissues."
    )
    pdf_pages = parse_document_locally(_make_text_pdf_bytes(pdf_text), "application/pdf", "bio.pdf")
    assert len(pdf_pages) == 1
    assert "Nutrition" in pdf_pages[0].text
    assert pdf_pages[0].extraction_method == "pymupdf"

    docx_pages = parse_document_locally(
        _make_docx_bytes(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "notes.docx",
    )
    assert len(docx_pages) == 1
    assert "# Chapter 1: Photosynthesis" in docx_pages[0].text
    assert len(docx_pages[0].tables) == 1

    pptx_pages = parse_document_locally(
        _make_pptx_bytes(),
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "slides.pptx",
    )
    assert len(pptx_pages) == 1
    assert "Newton's Second Law" in pptx_pages[0].text

    txt_pages = parse_document_locally(b"Probability ranges from 0 to 1.", "text/plain", "math.txt")
    assert len(txt_pages) == 1
    assert "Probability" in txt_pages[0].text

    img_pages = parse_document_locally(_make_png_bytes(), "image/png", "scan.png")
    assert len(img_pages) == 1
    assert img_pages[0].extraction_method == "image_needs_ocr"


def test_parse_legacy_ppt_and_unsupported_rejected():
    with pytest.raises(ValueError, match="Legacy binary .ppt"):
        parse_document_locally(b"dummy", "application/vnd.ms-powerpoint", "old.ppt")

    with pytest.raises(ValueError, match="Unsupported document format"):
        parse_document_locally(b"dummy", "application/octet-stream", "virus.exe")


def test_classifier_flags_scanned_pdf_and_image():
    classifier = DocumentClassifier()
    scanned = parse_document_locally(_make_blank_pdf_bytes(), "application/pdf", "scanned.pdf")
    res_pdf = classifier.classify(scanned)
    assert res_pdf.ocr_required is True
    assert res_pdf.pages_needing_ocr == [1]

    img = parse_document_locally(_make_png_bytes(), "image/png", "page.png")
    res_img = classifier.classify(img)
    assert res_img.ocr_required is True

    rich = [ExtractedPage(page_number=1, text="A" * 120, extraction_method="pymupdf")]
    res_rich = classifier.classify(rich)
    assert res_rich.ocr_required is False
    assert res_rich.pages_needing_ocr == []


def test_structure_detection_and_uncertain_flags():
    pages = [
        ExtractedPage(
            page_number=1,
            text=(
                "# Chapter 1: Motion\n"
                "1.1 Uniform Motion\n"
                "Definition: Speed is distance divided by time.\n"
                "v = d / t\n"
                "Example 1: A car travels 100 m in 5 s.\n"
                "Exercise 1.1"
            ),
        )
    ]
    sections = detect_document_structure(pages)
    by_type = {s.section_type: s for s in sections}
    assert "chapter" in by_type and by_type["chapter"].uncertain is False
    assert "definition" in by_type and by_type["definition"].uncertain is False
    assert "example" in by_type
    assert "exercise" in by_type
    assert "topic" in by_type and by_type["topic"].uncertain is True
    assert "formula" in by_type and by_type["formula"].uncertain is True


def test_chunking_preserves_tables_and_deduplicates():
    pages = [
        ExtractedPage(
            page_number=1,
            text="Intro paragraph about photosynthesis and light reactions.\n\nIntro paragraph about photosynthesis and light reactions.",
            tables=[{"rows": [["Reactant", "Product"], ["CO2", "Glucose"]]}],
        )
    ]
    sections = detect_document_structure(pages)
    chunks = chunk_document(pages, sections, chunk_size_tokens=120, overlap_tokens=20)
    assert len(chunks) >= 1
    assert any("[Table]" in c.content and "CO2 | Glucose" in c.content for c in chunks)
    hashes = [c.content_hash for c in chunks]
    assert len(hashes) == len(set(hashes))
    assert compute_chunk_hash("Hello   World") == compute_chunk_hash("hello world")


# ─── Orchestrator Routing & Task Classification ────────

def test_task_classifier_and_router_locked_architecture():
    classifier = TaskClassifier()
    router = OrchestratorRouter()

    assert classifier.classify_question("Explain cell", "document_only", True) == TaskType.DOCUMENT_QA
    assert classifier.classify_question("Explain cell", "hybrid", True) == TaskType.HYBRID_QA
    assert classifier.classify_question("Explain cell", "general_knowledge", False) == TaskType.GENERAL_QA
    assert classifier.classify_intent_fast("Give me a formula for velocity") == "formula"
    assert classifier.classify_intent_fast("5 marks board exam question") == "exam"

    d_lesson = router.route(TaskType.LESSON_GENERATION, has_document_context=False)
    assert d_lesson.primary_provider == "nvidia"
    assert d_lesson.needs_rag is False

    d_lesson_doc = router.route(TaskType.LESSON_GENERATION, has_document_context=True)
    assert d_lesson_doc.primary_provider == "nvidia"
    assert d_lesson_doc.needs_rag is True

    assert router.route(TaskType.DOCUMENT_QA).primary_provider == "nvidia"
    assert router.route(TaskType.DOCUMENT_QA).needs_rag is True
    assert router.route(TaskType.DOCUMENT_OCR).primary_provider == "none"
    assert router.route(TaskType.DOCUMENT_EMBEDDING).primary_provider == "jina"
    assert router.route(TaskType.FAST_CLASSIFICATION).primary_provider == "groq"
    assert router.route(TaskType.QUERY_REWRITE).primary_provider == "groq"


# ─── Provider Missing Keys, Retry, 429 & Timeout ───────

@pytest.mark.asyncio
async def test_providers_fail_honestly_when_keys_missing():
    nvidia = NvidiaProvider(api_key="")
    jina = JinaProvider(api_key="")
    groq = GroqProvider(api_key="")

    assert nvidia.model == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert jina.embedding_model == "jina-embeddings-v5-text-small"
    assert jina.embedding_dim == 1024
    assert jina.reranker_model == "jina-reranker-v3.5"
    assert groq.model == "qwen/qwen3.8-27b"

    with pytest.raises(ProviderNotConfiguredError, match="NVIDIA_API_KEY"):
        await nvidia.generate("hello")
    with pytest.raises(ProviderNotConfiguredError, match="JINA_API_KEY"):
        await jina.embed_texts(["hello"])
    with pytest.raises(ProviderNotConfiguredError, match="JINA_API_KEY"):
        await jina.rerank("q", ["doc"], top_n=1)
    with pytest.raises(ProviderNotConfiguredError, match="GROQ_API_KEY"):
        await groq.generate("hello")


@pytest.mark.asyncio
async def test_execute_with_retry_handles_429_timeout_and_4xx():
    calls = 0

    async def flaky_429():
        nonlocal calls
        calls += 1
        req = httpx.Request("POST", "https://example.com")
        if calls < 2:
            res = httpx.Response(429, headers={"retry-after": "0"}, request=req)
            raise httpx.HTTPStatusError("rate limit", request=req, response=res)
        return "ok"

    assert await execute_with_retry("nvidia", flaky_429, max_retries=2, base_delay=0.01) == "ok"
    assert calls == 2

    async def always_429():
        req = httpx.Request("POST", "https://example.com")
        res = httpx.Response(429, headers={"retry-after": "0"}, request=req)
        raise httpx.HTTPStatusError("rate limit", request=req, response=res)

    with pytest.raises(ProviderRateLimitError):
        await execute_with_retry("nvidia", always_429, max_retries=1, base_delay=0.01)

    async def always_timeout():
        raise httpx.ReadTimeout("timed out")

    with pytest.raises(ProviderTimeoutError):
        await execute_with_retry("nvidia", always_timeout, max_retries=1, base_delay=0.01)

    async def client_400():
        req = httpx.Request("POST", "https://example.com")
        res = httpx.Response(400, request=req)
        raise httpx.HTTPStatusError("bad request", request=req, response=res)

    with pytest.raises(ProviderError, match="HTTP 400"):
        await execute_with_retry("nvidia", client_400, max_retries=2, base_delay=0.01)


@pytest.mark.asyncio
async def test_jina_embed_validates_1024_dim_and_task_mode():
    jina = JinaProvider(api_key="jina_fake_test_key", embedding_dim=1024)
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "data": [{"index": 0, "embedding": [0.1] * 512}],  # wrong dim!
        "usage": {"total_tokens": 10},
    }
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.ai.providers.jina_provider.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(ValueError, match="dimension mismatch"):
            await jina.embed_texts(["test"], task="retrieval.passage")

    call_payload = mock_client.post.await_args.kwargs["json"]
    assert call_payload["model"] == "jina-embeddings-v5-text-small"
    assert call_payload["task"] == "retrieval.passage"
    assert call_payload["dimensions"] == 1024
    assert call_payload["normalized"] is True


@pytest.mark.asyncio
async def test_jina_reranker_preserves_metadata_and_falls_back_gracefully():
    from uuid import uuid4

    c1 = RetrievedChunk(uuid4(), uuid4(), "Doc A", 1, "Photosynthesis in leaves", "h1", 0.70, {"section": "S1"})
    c2 = RetrievedChunk(uuid4(), uuid4(), "Doc B", 4, "Force equals mass times acceleration", "h2", 0.65, {"section": "S2"})

    jina = JinaProvider(api_key="jina_fake_test_key", reranker_enabled=True, reranker_candidate_limit=10)
    jina.rerank = AsyncMock(
        return_value=RerankResult(
            items=[RerankItem(index=1, relevance_score=0.91), RerankItem(index=0, relevance_score=0.12)],
            model="jina-reranker-v3.5",
            usage=ProviderUsage(input_tokens=40),
        )
    )
    ranked, used = await rerank_chunks_with_jina("formula for force", [c1, c2], top_k=2, jina=jina)
    assert used is True
    assert ranked[0].document_title == "Doc B"
    assert ranked[0].page_number == 4
    assert ranked[0].metadata["section"] == "S2"
    assert ranked[0].metadata["rerank_score"] == 0.91

    # Graceful fallback when Jina reranker fails (e.g. HTTP 429)
    jina.rerank = AsyncMock(side_effect=ProviderRateLimitError("jina", "Rate limited", status_code=429))
    fallback, used_fb = await rerank_chunks_with_jina("formula for force", [c1, c2], top_k=2, jina=jina)
    assert used_fb is False
    assert len(fallback) == 2


@pytest.mark.asyncio
async def test_nvidia_official_payload_and_sanitized_404_no_retry():
    nvidia = NvidiaProvider(api_key="nvapi-TESTSECRETKEY1234567890", max_retries=3)
    req = httpx.Request("POST", "https://integrate.api.nvidia.com/v1/chat/completions")
    res_404 = httpx.Response(
        404,
        text=(
            '{"status":404,"title":"Not Found",'
            '"detail":"Function \'abc-123\': Not found for account \'ACC_SECRET_ID\' '
            'using key nvapi-TESTSECRETKEY1234567890"}'
        ),
        request=req,
    )
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(side_effect=httpx.HTTPStatusError("404", request=req, response=res_404))
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.ai.providers.nvidia_provider.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(ProviderError) as exc_info:
            await nvidia.generate("Reply OK", temperature=0.0, max_tokens=16, json_mode=False)

    err = exc_info.value
    # Never retry 404
    assert mock_client.post.await_count == 1
    # Verify exact official endpoint, auth header, locked model, and stream=False
    call_args = mock_client.post.await_args
    assert call_args.args[0] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert call_args.kwargs["headers"]["Authorization"] == "Bearer nvapi-TESTSECRETKEY1234567890"
    assert call_args.kwargs["headers"]["Content-Type"] == "application/json"
    assert call_args.kwargs["json"]["model"] == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert call_args.kwargs["json"]["stream"] is False
    assert "response_format" not in call_args.kwargs["json"]

    # Public message must not leak key, account ID, or raw body
    assert str(err) == "[nvidia] Request rejected by provider (HTTP 404)."
    assert "ACC_SECRET_ID" not in str(err)
    assert "TESTSECRETKEY" not in str(err)

    # Internal detail preserves diagnostic title/function ID while redacting secrets/account ID
    assert err.status_code == 404
    assert err.internal_detail is not None
    assert "Not Found" in err.internal_detail
    assert "abc-123" in err.internal_detail
    assert "ACC_SECRET_ID" not in err.internal_detail
    assert "<REDACTED_ACCOUNT>" in err.internal_detail
    assert "TESTSECRETKEY" not in err.internal_detail
    assert "<REDACTED_KEY>" in err.internal_detail


# ─── Usage Budget & Structured Lesson Validation ───────

@pytest.mark.asyncio
async def test_usage_tracker_blocks_when_budget_exceeded(test_session, monkeypatch):
    tracker = UsageTracker(test_session)
    cost = estimate_cost_usd(
        "jina",
        ProviderUsage(input_tokens=500_000, output_tokens=0, embedding_tokens=1_000_000),
    )
    assert cost > 0

    monkeypatch.setattr(settings, "AI_MAX_OCR_PAGES_PER_DOC", 5)
    with pytest.raises(UsageBudgetExceededError, match="per-document limit"):
        await tracker.check_budget(ocr_pages_requested=8)

    monkeypatch.setattr(settings, "AI_MAX_DAILY_REQUESTS", 1)
    await tracker.record("nvidia", settings.NVIDIA_MODEL, "lesson_generation")
    with pytest.raises(UsageBudgetExceededError, match="request budget"):
        await tracker.check_budget()


def test_structured_lesson_and_json_extraction_validation():
    raw = """```json
    {
      "lesson_title": "Photosynthesis Basics",
      "learning_objectives": ["Understand light and dark reactions"],
      "prerequisite_knowledge": ["Plant cells"],
      "introduction": "Plants make their own food using sunlight.",
      "main_concepts": [{"title": "Chlorophyll", "explanation": "Captures sunlight."}],
      "step_by_step_explanations": [{"step_number": 1, "heading": "Light Absorption", "detail": "Occurs in thylakoids."}],
      "examples": ["Green leaves in sunlight"],
      "real_world_applications": ["Oxygen generation"],
      "common_mistakes": ["Thinking plants do not respire"],
      "knowledge_check_questions": [{"question": "Where does photosynthesis occur?", "options": ["Chloroplast", "Nucleus"], "answer_hint": "Green organelle"}],
      "summary": ["Sunlight + CO2 + H2O -> Glucose + O2"],
      "suggested_next_topic": "Cellular Respiration"
    }
    ```"""
    parsed = extract_json_object(raw)
    lesson = StructuredLesson.model_validate(parsed)
    validated = ResponseValidator().validate_lesson(lesson)
    assert validated.lesson_title == "Photosynthesis Basics"
    assert len(validated.summary) == 1

    with pytest.raises(ValueError, match="valid JSON"):
        extract_json_object("plain non-json text")

    with pytest.raises(ValueError, match="empty answer"):
        ResponseValidator().validate_answer("   ")


def test_cosine_reranker_and_citations():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)

    c1 = RetrievedChunk(
        chunk_id=uuid4(),
        document_id=uuid4(),
        document_title="Physics Ch 1",
        page_number=2,
        content="General introduction to mechanics and motion.",
        content_hash="h1",
        similarity=0.80,
        metadata={"section_title": "Intro"},
    )
    c2 = RetrievedChunk(
        chunk_id=uuid4(),
        document_id=uuid4(),
        document_title="Physics Ch 1",
        page_number=4,
        content="Newton's second law states force equals mass times acceleration.",
        content_hash="h2",
        similarity=0.78,
        metadata={"section_title": "Second Law"},
    )
    ranked = rerank_chunks("Newton second law force acceleration", [c1, c2], top_k=2)
    assert ranked[0].page_number == 4
    ctx, cites = build_citations_and_context(ranked)
    assert "[Source 1]" in ctx
    assert cites[0].document_title == "Physics Ch 1"
    assert cites[0].page_number == 4
