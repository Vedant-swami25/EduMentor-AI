"""Level-, mode-, and difficulty-aware personalized question generator."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.providers.base_provider import ProviderError, extract_json_object


@dataclass
class GeneratedQuestion:
    question_type: str
    question_text: str
    options: list[str] = field(default_factory=list)
    expected_answer: str = ""
    rubric: str = ""
    concept_label: str = "General"
    marks: float = 1.0
    tolerance: float = 0.02


class QuestionGenerator:
    def __init__(self, registry: ProviderRegistry | None = None) -> None:
        self.registry = registry or ProviderRegistry()

    async def generate_for_assessment(
        self,
        *,
        topic: str,
        education_level: str,
        board: str | None,
        learning_mode: str,
        difficulty: str,
        language: str,
        lesson_json: dict[str, Any] | None = None,
        count: int = 5,
        marks_per_question: int = 2,
        use_llm: bool = True,
    ) -> list[GeneratedQuestion]:
        fixed_marks = float(max(1, min(5, int(marks_per_question))))
        if use_llm and self.registry.nvidia.is_configured:
            try:
                level_desc = (
                    "Independent Learner"
                    if education_level == "others"
                    else education_level.replace("class_", "Class ")
                )
                system_prompt = (
                    "You are an expert school and college assessment designer. "
                    "Strictly match the student's grade level — never give college-level questions to school students. "
                    "Include a balanced mix of conceptual, theory, explanation-based, application-based, numerical (where relevant), "
                    "and short-answer questions. NEVER generate only one-word or recall-only questions. "
                    "Return JSON ONLY."
                )
                prompt = (
                    f"Topic: {topic}\nStudent Level: {level_desc} ({board or 'General'})\n"
                    f"Mode: {learning_mode}\nDifficulty: {difficulty}\nLanguage: {language}\n"
                    f"Question Count: {count}\nMarks Per Question: {int(fixed_marks)}\n"
                    'Return JSON: {"questions": [{"question_type": "conceptual_reasoning|short_text|explanation|application|numerical|formula|mcq", '
                    '"question_text": "string", "options": ["string"], "expected_answer": "string", '
                    f'"rubric": "string", "concept_label": "string", "marks": {int(fixed_marks)}}}]}}'
                )
                max_tok = min(4096, 900 + count * 130)
                resp = await self.registry.nvidia.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=0.35,
                    max_tokens=max_tok,
                    json_mode=True,
                )
                data = extract_json_object(resp.text)
                parsed = [
                    GeneratedQuestion(
                        question_type=str(q.get("question_type") or "short_text"),
                        question_text=str(q["question_text"]),
                        options=[str(o) for o in (q.get("options") or [])],
                        expected_answer=str(q.get("expected_answer") or ""),
                        rubric=str(q.get("rubric") or "Conceptual accuracy and clear reasoning"),
                        concept_label=str(q.get("concept_label") or topic),
                        marks=fixed_marks,
                    )
                    for q in (data.get("questions") or [])
                    if q.get("question_text")
                ]
                if parsed:
                    return parsed[:count]
            except (ProviderError, ValueError, KeyError):
                pass

        return self._deterministic_questions(topic, lesson_json or {}, learning_mode, count)

    @staticmethod
    def _deterministic_questions(
        topic: str,
        lesson_json: dict[str, Any],
        learning_mode: str,
        count: int,
    ) -> list[GeneratedQuestion]:
        concepts = list(lesson_json.get("main_concepts") or [])
        summary = list(lesson_json.get("summary") or [])
        kcq_list = list(lesson_json.get("knowledge_check_questions") or [])
        qs: list[GeneratedQuestion] = []

        # Include lesson knowledge checks first
        for kcq in kcq_list:
            q_text = str(kcq.get("question") or "").strip()
            if not q_text:
                continue
            opts = [str(o) for o in (kcq.get("options") or [])]
            hint = str(kcq.get("answer_hint") or "").strip()
            qs.append(
                GeneratedQuestion(
                    question_type="mcq" if opts else "short_text",
                    question_text=q_text,
                    options=opts,
                    expected_answer=hint or (opts[0] if opts else topic),
                    rubric="Key conceptual takeaway from the lesson.",
                    concept_label=topic,
                    marks=1.0 if opts else 2.0,
                )
            )

        # Build concept-aligned conceptual / true-false / fill-blank questions
        for c in concepts:
            if len(qs) >= count:
                break
            c_title = str(c.get("title") or topic)
            c_exp = str(c.get("explanation") or topic)
            qs.append(
                GeneratedQuestion(
                    question_type="short_text" if learning_mode == "basic_overview" else "conceptual_reasoning",
                    question_text=f"Explain '{c_title}' and why it matters in {topic}.",
                    expected_answer=c_exp,
                    rubric="Cover the core definition and role within the topic.",
                    concept_label=c_title[:180],
                    marks=2.0,
                )
            )

        if len(qs) < count:
            sum_text = str(summary[0]) if summary else f"{topic} core concept."
            qs.append(
                GeneratedQuestion(
                    question_type="true_false",
                    question_text=f"True or False: {sum_text}",
                    options=["True", "False"],
                    expected_answer="True",
                    rubric="Recognize the core summary statement accurately.",
                    concept_label=topic,
                    marks=1.0,
                )
            )

        if len(qs) < count:
            qs.append(
                GeneratedQuestion(
                    question_type="explanation",
                    question_text=f"Summarize the most important takeaway from '{topic}' with one example.",
                    expected_answer=sum_text if summary else topic,
                    rubric="Clarity, accuracy, and relevance of example.",
                    concept_label=topic,
                    marks=3.0,
                )
            )

        return qs[:count]
