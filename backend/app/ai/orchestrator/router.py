"""Explicit routing policy: Nemotron 3.5 Super VL (primary), Jina (embed/rerank), Groq (fast support)."""
from dataclasses import dataclass

from app.ai.orchestrator.task_classifier import TaskType


@dataclass(frozen=True)
class RoutingDecision:
    primary_provider: str
    needs_rag: bool = False
    use_fast_support: bool = False
    rationale: str = ""


ROUTING_TABLE: dict[TaskType, RoutingDecision] = {
    TaskType.LESSON_GENERATION: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=False,
        rationale="Nemotron 3.5 Super VL 120B A12B owns lesson planning and personalized synthesis.",
    ),
    TaskType.DOCUMENT_QA: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=True,
        rationale="Retrieve grounded chunks via Jina embeddings + pgvector + Jina reranker; reason with Nemotron.",
    ),
    TaskType.HYBRID_QA: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=True,
        rationale="Combine document chunks (Jina RAG) with Nemotron general reasoning, keeping citations distinct.",
    ),
    TaskType.GENERAL_QA: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=False,
        rationale="General educational reasoning routed directly to Nemotron.",
    ),
    TaskType.DOCUMENT_OCR: RoutingDecision(
        primary_provider="none",
        rationale="No active OCR provider is configured (Jina Embeddings/Reranker do not provide OCR).",
    ),
    TaskType.DOCUMENT_EMBEDDING: RoutingDecision(
        primary_provider="jina",
        rationale="1024-dim vector embeddings are routed exclusively to jina-embeddings-v5-text-small.",
    ),
    TaskType.DOCUMENT_STRUCTURE: RoutingDecision(
        primary_provider="nvidia",
        rationale="Document structure assistance uses local extraction first, with Nemotron for reasoning when needed.",
    ),
    TaskType.FAST_CLASSIFICATION: RoutingDecision(
        primary_provider="groq",
        rationale="Fast lightweight classification routed to Groq qwen/qwen3.8-27b.",
    ),
    TaskType.QUERY_REWRITE: RoutingDecision(
        primary_provider="groq",
        rationale="Short auxiliary query rewrite routed to Groq qwen/qwen3.8-27b.",
    ),
}


class OrchestratorRouter:
    def route(self, task_type: TaskType, has_document_context: bool = False) -> RoutingDecision:
        decision = ROUTING_TABLE[task_type]
        if task_type == TaskType.LESSON_GENERATION and has_document_context:
            return RoutingDecision(
                primary_provider="nvidia",
                needs_rag=True,
                rationale="Lesson grounded in uploaded document: retrieve via Jina RAG, synthesize with Nemotron.",
            )
        return decision
