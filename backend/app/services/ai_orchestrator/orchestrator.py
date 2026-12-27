from typing import Optional, List, Dict, Any
from uuid import UUID
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.services.ai_orchestrator.providers import (
    AIProvider,
    NemotronProvider,
    MistralProvider,
    GroqProvider,
    GeminiProvider,
)
from app.services.rag.retriever import RAGService
from app.services.ai_orchestrator.prompts import (
    SYSTEM_PROMPT,
    TOPIC_LESSON_BASIC,
    TOPIC_LESSON_EXAM,
    TOPIC_LESSON_MASTERY,
    DOCUMENT_QA_SYSTEM,
    DOCUMENT_QA_USER,
    EXPLANATION_DOC_SYSTEM,
    EXPLANATION_DOC_USER,
    SUMMARIZATION_SYSTEM,
    SUMMARIZATION_USER,
)
from app.db.repositories.student_profiles import StudentProfileRepository
from app.db.models.student_profile import StudentProfile
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("ai_orchestrator")


class LessonMode(str, Enum):
    BASIC = "basic"
    EXAM = "exam"
    MASTERY = "mastery"


class Language(str, Enum):
    EN = "en"
    HI = "hi"
    HINGLISH = "hinglish"


class LessonPlan(BaseModel):
    """Structured lesson plan output."""
    title: str
    learning_objectives: List[str]
    sections: List[Dict[str, Any]]
    examples: List[str]
    practice_questions: List[Dict[str, Any]]
    summary: List[str]
    next_step: Optional[str] = None


class DocumentAnswer(BaseModel):
    """Document Q&A output."""
    answer: str
    sources: List[Dict[str, Any]]
    grounded: bool
    language: str


class CurriculumContext(BaseModel):
    """Curriculum identifiers for topic-based learning."""
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    chapter_id: Optional[str] = None
    chapter_name: Optional[str] = None
    topic_id: Optional[str] = None
    topic_name: Optional[str] = None


class AIOrchestrationResult(BaseModel):
    """Result of AI orchestration."""
    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None
    providers_used: List[str] = []
    grounded: bool = False


class AIOrchestrator:
    """
    AI Orchestrator - Coordinates multiple AI providers for educational tasks.
    
    Architecture:
    - Nemotron: Lead reasoning, lesson generation, grounded answers, synthesis
    - Mistral: Document OCR, parsing, structure extraction, RAG preparation
    - Groq: Fast classification, intent detection, lightweight tasks
    - Gemini: Future TTS/multimodal (Phase 3)
    
    Decision Logic:
    - Document Q&A: Mistral (retrieve) → Nemotron (grounded answer)
    - Topic lesson (no doc): Nemotron (primary) + Groq (classification if needed)
    - Simple classification: Groq
    - Document preprocessing: Mistral
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.student_repo = StudentProfileRepository(session)
        self.rag_service = RAGService(session)
        
        # Initialize providers
        self.nemotron = NemotronProvider()
        self.mistral = MistralProvider()
        self.groq = GroqProvider()
        self.gemini = GeminiProvider()
        
        self.providers = {
            "nemotron": self.nemotron,
            "mistral": self.mistral,
            "groq": self.groq,
            "gemini": self.gemini,
        }
    
    def _get_student_context(self, profile: StudentProfile) -> Dict[str, Any]:
        """Build student context dictionary for prompts."""
        return {
            "education_level": profile.education_level.value if profile.education_level else "unknown",
            "board": profile.board.value if profile.board else "CBSE",
            "subjects": ", ".join(profile.subjects) if profile.subjects else "Not specified",
            "strong_subjects": ", ".join(profile.strong_subjects) if profile.strong_subjects else "None",
            "weak_subjects": ", ".join(profile.weak_subjects) if profile.weak_subjects else "None",
            "learning_objectives": ", ".join(profile.learning_objectives) if profile.learning_objectives else "General learning",
            "language": profile.preferred_language or "en",
            "teaching_style": ", ".join(profile.teaching_style) if profile.teaching_style else "Not specified",
            "available_time": profile.available_learning_time or "30_minutes",
            "desired_depth": profile.desired_depth or "standard",
            "existing_knowledge": profile.existing_knowledge or "beginner",
        }
    
    def _get_language_name(self, lang: str) -> str:
        """Convert language code to full name."""
        mapping = {
            "en": "English",
            "hi": "Hindi",
            "hinglish": "Hinglish (mix of Hindi and English)",
        }
        return mapping.get(lang, "English")
    
    async def generate_topic_lesson(
        self,
        user_id: UUID,
        topic: str,
        mode: LessonMode,
        curriculum_context: Optional[CurriculumContext] = None,
        language: Language = Language.EN,
    ) -> AIOrchestrationResult:
        """
        Generate a structured lesson for a topic.
        
        Flow:
        1. Get student profile
        2. Select appropriate prompt template based on mode
        3. Use Nemotron (primary) to generate structured lesson
        4. Optionally use Groq for intent classification if needed
        """
        try:
            # Get student profile
            profile = await self.student_repo.get_by_user_id(user_id)
            if not profile:
                return AIOrchestrationResult(
                    success=False,
                    error="Student profile not found",
                )
            
            student_context = self._get_student_context(profile)
            student_context["language"] = self._get_language_name(language.value)
            
            # Add curriculum context if provided
            if curriculum_context:
                student_context.update({
                    "subject_name": curriculum_context.subject_name or "General",
                    "chapter_name": curriculum_context.chapter_name or "",
                    "topic_name": curriculum_context.topic_name or topic,
                })
            
            # Select prompt based on mode
            if mode == LessonMode.BASIC:
                prompt_template = TOPIC_LESSON_BASIC
            elif mode == LessonMode.EXAM:
                prompt_template = TOPIC_LESSON_EXAM
            elif mode == LessonMode.MASTERY:
                prompt_template = TOPIC_LESSON_MASTERY
            else:
                prompt_template = TOPIC_LESSON_BASIC
            
            # Build full prompt
            system_prompt = SYSTEM_PROMPT.format(**student_context)
            user_prompt = prompt_template.format(
                topic=topic,
                **student_context,
            )
            
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            
            # Use Nemotron for lesson generation (lead reasoning model)
            if not self.nemotron.is_configured:
                return AIOrchestrationResult(
                    success=False,
                    error="Nemotron (lead AI) not configured",
                )
            
            logger.info("generating_topic_lesson", user_id=str(user_id), topic=topic, mode=mode.value)
            
            lesson = await self.nemotron.generate_structured(
                full_prompt,
                LessonPlan,
                temperature=0.7 if mode == LessonMode.BASIC else 0.5,
            )
            
            return AIOrchestrationResult(
                success=True,
                result=lesson,
                providers_used=["nemotron"],
                grounded=False,  # Topic lessons aren't document-grounded
            )
            
        except Exception as e:
            logger.error("topic_lesson_generation_failed", user_id=str(user_id), error=str(e))
            return AIOrchestrationResult(
                success=False,
                error=f"Lesson generation failed: {str(e)}",
            )
    
    async def answer_document_question(
        self,
        user_id: UUID,
        document_id: UUID,
        question: str,
        language: Language = Language.EN,
    ) -> AIOrchestrationResult:
        """
        Answer a question about a document using RAG.
        
        Flow:
        1. Retrieve relevant chunks via RAG (user-isolated)
        2. Build context with citations
        3. Use Nemotron to generate grounded answer
        4. Return answer with source citations
        """
        try:
            profile = await self.student_repo.get_by_user_id(user_id)
            if not profile:
                return AIOrchestrationResult(
                    success=False,
                    error="Student profile not found",
                )
            
            student_context = self._get_student_context(profile)
            language_name = self._get_language_name(language.value)
            
            # Use RAG service to retrieve and build context
            rag_result = await self.rag_service.answer_question(
                user_id=user_id,
                document_id=document_id,
                question=question,
                language=language.value,
            )
            
            if not rag_result.get("grounded", False):
                # No relevant context found
                return AIOrchestrationResult(
                    success=True,
                    result=DocumentAnswer(
                        answer="The uploaded document doesn't contain enough information to answer this question. You can try rephrasing or ask about a different topic from the document.",
                        sources=[],
                        grounded=False,
                        language=language.value,
                    ),
                    providers_used=["rag"],
                    grounded=False,
                )
            
            # Build prompt for Nemotron
            system_prompt = DOCUMENT_QA_SYSTEM
            user_prompt = DOCUMENT_QA_USER.format(
                education_level=student_context["education_level"],
                board=student_context["board"],
                language=language_name,
                weak_subjects=student_context["weak_subjects"],
                existing_knowledge=student_context["existing_knowledge"],
                context=rag_result["context"],
                question=question,
            )
            
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            
            # Use Nemotron for grounded answer generation
            if not self.nemotron.is_configured:
                return AIOrchestrationResult(
                    success=False,
                    error="Nemotron not configured for grounded answers",
                )
            
            logger.info("answering_document_question", user_id=str(user_id), document_id=str(document_id))
            
            # We need the answer as text, not structured (since answer format varies)
            answer_text = await self.nemotron.generate(
                full_prompt,
                temperature=0.5,
            )
            
            return AIOrchestrationResult(
                success=True,
                result=DocumentAnswer(
                    answer=answer_text,
                    sources=rag_result["sources"],
                    grounded=True,
                    language=language.value,
                ),
                providers_used=["nemotron", "rag", "mistral"],
                grounded=True,
            )
            
        except Exception as e:
            logger.error("document_qa_failed", user_id=str(user_id), document_id=str(document_id), error=str(e))
            return AIOrchestrationResult(
                success=False,
                error=f"Document Q&A failed: {str(e)}",
            )
    
    async def explain_document_content(
        self,
        user_id: UUID,
        document_id: UUID,
        concept: str,
        language: Language = Language.EN,
    ) -> AIOrchestrationResult:
        """
        Explain a concept using document as reference.
        """
        try:
            profile = await self.student_repo.get_by_user_id(user_id)
            if not profile:
                return AIOrchestrationResult(
                    success=False,
                    error="Student profile not found",
                )
            
            student_context = self._get_student_context(profile)
            language_name = self._get_language_name(language.value)
            
            # Use RAG to get relevant context
            rag_result = await self.rag_service.answer_question(
                user_id=user_id,
                document_id=document_id,
                question=f"Explain {concept} from the document",
                language=language.value,
            )
            
            if not rag_result.get("grounded", False):
                return AIOrchestrationResult(
                    success=True,
                    result=DocumentAnswer(
                        answer=f"The document doesn't contain enough information about '{concept}' to provide a grounded explanation.",
                        sources=[],
                        grounded=False,
                        language=language.value,
                    ),
                    providers_used=["rag"],
                    grounded=False,
                )
            
            # Use Nemotron for explanation
            system_prompt = EXPLANATION_DOC_SYSTEM
            user_prompt = EXPLANATION_DOC_USER.format(
                concept=concept,
                education_level=student_context["education_level"],
                board=student_context["board"],
                language=language_name,
                weak_subjects=student_context["weak_subjects"],
                existing_knowledge=student_context["existing_knowledge"],
                context=rag_result["context"],
            )
            
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            
            if not self.nemotron.is_configured:
                return AIOrchestrationResult(
                    success=False,
                    error="Nemotron not configured",
                )
            
            lesson = await self.nemotron.generate_structured(
                full_prompt,
                LessonPlan,
                temperature=0.6,
            )
            
            return AIOrchestrationResult(
                success=True,
                result=lesson,
                providers_used=["nemotron", "rag"],
                grounded=True,
            )
            
        except Exception as e:
            logger.error("document_explanation_failed", user_id=str(user_id), error=str(e))
            return AIOrchestrationResult(
                success=False,
                error=f"Explanation failed: {str(e)}",
            )
    
    async def summarize_document_section(
        self,
        user_id: UUID,
        document_id: UUID,
        topic: str,
        language: Language = Language.EN,
    ) -> AIOrchestrationResult:
        """
        Generate a summary of a document section.
        """
        try:
            profile = await self.student_repo.get_by_user_id(user_id)
            if not profile:
                return AIOrchestrationResult(
                    success=False,
                    error="Student profile not found",
                )
            
            student_context = self._get_student_context(profile)
            language_name = self._get_language_name(language.value)
            
            rag_result = await self.rag_service.answer_question(
                user_id=user_id,
                document_id=document_id,
                question=f"Summarize {topic}",
                language=language.value,
            )
            
            if not rag_result.get("grounded", False):
                return AIOrchestrationResult(
                    success=True,
                    result={"summary": "No relevant content found in document for this topic."},
                    providers_used=["rag"],
                    grounded=False,
                )
            
            # Use Nemotron for summarization
            system_prompt = SUMMARIZATION_SYSTEM
            user_prompt = SUMMARIZATION_USER.format(
                topic=topic,
                education_level=student_context["education_level"],
                language=language_name,
                context=rag_result["context"],
            )
            
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            
            if not self.nemotron.is_configured:
                return AIOrchestrationResult(
                    success=False,
                    error="Nemotron not configured",
                )
            
            # Use structured output for summary
            class SummaryOutput(BaseModel):
                summary_points: List[str]
                key_definitions: List[str]
                key_formulas: List[str]
                examples: List[str]
            
            summary = await self.nemotron.generate_structured(
                full_prompt,
                SummaryOutput,
                temperature=0.3,
            )
            
            return AIOrchestrationResult(
                success=True,
                result=summary,
                providers_used=["nemotron", "rag"],
                grounded=True,
            )
            
        except Exception as e:
            logger.error("summarization_failed", user_id=str(user_id), error=str(e))
            return AIOrchestrationResult(
                success=False,
                error=f"Summarization failed: {str(e)}",
            )
    
    def get_provider_status(self) -> Dict[str, Any]:
        """Get status of all AI providers."""
        return {
            name: provider.get_status()
            for name, provider in self.providers.items()
        }