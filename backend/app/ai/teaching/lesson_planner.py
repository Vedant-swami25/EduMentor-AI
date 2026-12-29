"""Strict 12-section structured lesson schema & mode-aware prompt planner."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.ai.teaching.teaching_context import TeachingContext

LearningMode = Literal["basic_overview", "for_exam", "topic_mastery"]
AnswerSource = Literal["document_only", "general_knowledge", "hybrid"]
LanguageCode = Literal["en", "hi", "hinglish", "mr"]


class LessonConcept(BaseModel):
    title: str
    explanation: str


class LessonStep(BaseModel):
    step_number: int
    heading: str
    detail: str


class KnowledgeCheckQuestion(BaseModel):
    question: str
    options: list[str] = Field(default_factory=list)
    answer_hint: str = ""


class StructuredLesson(BaseModel):
    """Structured teaching-first lesson contract validated from Nemotron output.

    Optional fields default safely so older persisted lessons remain valid.
    """

    lesson_title: str
    learning_objectives: list[str] = Field(min_length=1)
    prerequisite_knowledge: list[str] = Field(default_factory=list)
    introduction: str
    simple_explanation: str = ""
    detailed_explanation: str = ""
    definitions: list[str] = Field(default_factory=list)
    formulas: list[str] = Field(default_factory=list)
    main_concepts: list[LessonConcept] = Field(min_length=1)
    step_by_step_explanations: list[LessonStep] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    real_world_applications: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)
    important_points: list[str] = Field(default_factory=list)
    knowledge_check_questions: list[KnowledgeCheckQuestion] = Field(default_factory=list)
    summary: list[str] = Field(min_length=1)
    suggested_next_topic: str


def detect_followup_intent(message: str) -> str:
    """Classify a student's follow-up turn deterministically without an extra LLM call."""
    low = (message or "").strip().lower()
    if any(
        kw in low
        for kw in (
            "don't understand",
            "dont understand",
            "didn't understand",
            "didnt understand",
            "simpler",
            "simple words",
            "explain again",
            "easier",
            "confusing",
            "samajh nahi",
        )
    ):
        return "simpler_explanation"
    if any(kw in low for kw in ("summary", "summarize", "summarise", "recap", "in short")):
        return "summary_request"
    if any(
        kw in low
        for kw in (
            "give me a question",
            "give me one question",
            "practice question",
            "quiz me",
            "test me",
            "ask me",
        )
    ):
        return "practice_question"
    if any(kw in low for kw in ("example", "illustration", "real life", "real-world")):
        return "example_request"
    return "doubt"


MODE_INSTRUCTIONS: dict[str, str] = {
    "basic_overview": (
        "MODE: BASIC OVERVIEW. Keep explanations intuitive, beginner-friendly, and clear. "
        "Include relatable examples, short knowledge checks, and a concise summary."
    ),
    "for_exam": (
        "MODE: FOR EXAM. Emphasize high-yield definitions, formulas, exam-relevant points, "
        "practice questions, and rapid revision bullets. Do not invent official exam blueprints."
    ),
    "topic_mastery": (
        "MODE: TOPIC MASTERY. Provide deep conceptual rigor, prerequisites, subtopics, "
        "worked examples, real-world applications, common misconceptions, and probing concept checks."
    ),
}


def build_lesson_prompts(
    topic: str,
    mode: LearningMode,
    context: TeachingContext,
    exam_details: str | None = None,
    document_context: str | None = None,
    answer_source: AnswerSource = "general_knowledge",
) -> tuple[str, str]:
    system_prompt = (
        "You are EduMentorAI's lead personalized teacher powered by Nemotron 3.5 Super VL. "
        "TEACH FIRST: always explain concepts clearly with examples before asking any questions. "
        "Break difficult ideas into simple steps suitable for the student's class and board. "
        "Respond strictly with a single valid JSON object matching the requested schema. "
        "Never fabricate document citations or invent content missing from uploaded material. "
        "Distinguish document-supported statements from supplementary general knowledge. "
        f"STRICT OUTPUT LANGUAGE REQUIREMENT: {context.language_instruction} "
        "Never fall back to English when Hindi, Marathi, or Hinglish is requested."
    )

    schema_spec = """
{
  "lesson_title": "string",
  "learning_objectives": ["string"],
  "prerequisite_knowledge": ["string"],
  "introduction": "string",
  "simple_explanation": "string",
  "detailed_explanation": "string",
  "definitions": ["string"],
  "formulas": ["string"],
  "main_concepts": [{"title": "string", "explanation": "string"}],
  "step_by_step_explanations": [{"step_number": 1, "heading": "string", "detail": "string"}],
  "examples": ["string"],
  "real_world_applications": ["string"],
  "common_mistakes": ["string"],
  "important_points": ["string"],
  "knowledge_check_questions": [{"question": "string", "options": ["string"], "answer_hint": "string"}],
  "summary": ["string"],
  "suggested_next_topic": "string"
}
""".strip()

    doc_section = ""
    if document_context:
        grounding_rule = (
            "Answer ONLY using the uploaded document excerpts below. If information is missing, explicitly state that it is not present in the document."
            if answer_source == "document_only"
            else "Combine the uploaded document excerpts (citing [Source N]) with clear general subject knowledge, clearly distinguishing what came from the document."
        )
        doc_section = f"\n\nDOCUMENT GROUNDING RULE:\n{grounding_rule}\n\nSOURCE EXCERPTS:\n{document_context}\n"

    exam_section = f"\nExam Context Provided by Student: {exam_details}\n" if exam_details else ""

    user_prompt = (
        f"Topic to teach: {topic}\n\n"
        f"STUDENT PROFILE:\n{context.to_prompt_summary()}\n\n"
        f"REQUIRED OUTPUT LANGUAGE: {context.language_instruction}\n\n"
        f"{MODE_INSTRUCTIONS[mode]}{exam_section}{doc_section}\n"
        f"Return ONLY a valid JSON object containing EVERY key in this exact structure "
        f"(do NOT omit summary or suggested_next_topic):\n{schema_spec}"
    )
    return system_prompt, user_prompt
