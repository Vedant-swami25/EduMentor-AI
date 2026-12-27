"""Explicit routing policy: Nemotron (primary brain), Mistral (doc/RAG), Groq (fast support)."""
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
        rationale="Nemotron 3 Ultra 550B A55B owns lesson planning and personalized synthesis.",
    ),
    TaskType.DOCUMENT_QA: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=True,
        rationale="Retrieve grounded chunks via Mistral embeddings + pgvector; reason with Nemotron.",
    ),
    TaskType.HYBRID_QA: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=True,
        rationale="Combine document chunks with Nemotron general reasoning, keeping citations distinct.",
    ),
    TaskType.GENERAL_QA: RoutingDecision(
        primary_provider="nvidia",
        needs_rag=False,
        rationale="General educational reasoning routed directly to Nemotron.",
    ),
    TaskType.DOCUMENT_OCR: RoutingDecision(
        primary_provider="mistral",
        rationale="Document OCR is routed exclusively to Mistral OCR 4.1 when explicitly enabled.",
    ),
    TaskType.DOCUMENT_EMBEDDING: RoutingDecision(
        primary_provider="mistral",
        rationale="1024-dim vector embeddings are routed exclusively to mistral-embed.",
    ),
    TaskType.DOCUMENT_STRUCTURE: RoutingDecision(
        primary_provider="mistral",
        rationale="Document structure assistance is routed to Mistral specialist.",
    ),
    TaskType.FAST_CLASSIFICATION: RoutingDecision(
        primary_provider="groq",
        rationale="Fast lightweight classification routed to Groq llama-3.3-70b-versatile.",
    ),
    TaskType.QUERY_REWRITE: RoutingDecision(
        primary_provider="groq",
        rationale="Short auxiliary query rewrite routed to Groq llama-3.3-70b-versatile.",
    ),
}


class OrchestratorRouter:
    def route(self, task_type: TaskType, has_document_context: bool = False) -> RoutingDecision:
        decision = ROUTING_TABLE[task_type]
        if task_type == TaskType.LESSON_GENERATION and has_document_context:
            return RoutingDecision(
                primary_provider="nvidia",
                needs_rag=True,
                rationale="Lesson grounded in uploaded document: retrieve via RAG, synthesize with Nemotron.",
            )
        return decision
