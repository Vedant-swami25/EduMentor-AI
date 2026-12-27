"""Adaptive Recovery Engine (max 3 attempts per checkpoint/concept, NEVER repeats strategy)."""
from __future__ import annotations

from dataclasses import dataclass

from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.providers.base_provider import ProviderError, extract_json_object

RECOVERY_STRATEGIES: tuple[str, ...] = (
    "simpler_explanation",
    "real_world_analogy",
    "step_by_step",
    "visual_explanation",
    "worked_example",
    "prerequisite_revision",
    "guided_problem_solving",
)

MAX_RECOVERY_ATTEMPTS = 3


@dataclass
class RecoveryContent:
    strategy: str
    alternative_explanation: str
    recovery_question: str
    expected_answer: str


class RecoveryEngine:
    def __init__(self, registry: ProviderRegistry | None = None) -> None:
        self.registry = registry or ProviderRegistry()

    def choose_next_strategy(
        self, preferred: str | None, already_used: list[str]
    ) -> str:
        used_set = set(already_used)
        if preferred and preferred in RECOVERY_STRATEGIES and preferred not in used_set:
            return preferred
        for s in RECOVERY_STRATEGIES:
            if s not in used_set:
                return s
        return RECOVERY_STRATEGIES[0]

    async def build_recovery(
        self,
        *,
        concept_label: str,
        original_question: str,
        expected_answer: str,
        student_answer: str,
        misconception_desc: str,
        strategies_used: list[str],
        preferred_strategy: str | None = None,
        language: str = "en",
        use_llm: bool = True,
    ) -> RecoveryContent:
        strategy = self.choose_next_strategy(preferred_strategy, strategies_used)

        if use_llm and self.registry.nvidia.is_configured:
            try:
                system_prompt = (
                    "You are a warm, patient tutor powered by Nemotron 3 Ultra. "
                    "Never repeat the previous explanation. Use ONLY the requested teaching strategy. "
                    "Respond with a single JSON object."
                )
                prompt = (
                    f"Concept: {concept_label}\n"
                    f"Original Question: {original_question}\n"
                    f"Student Answer: {student_answer}\n"
                    f"Expected Answer: {expected_answer}\n"
                    f"Possible Gap: {misconception_desc}\n"
                    f"REQUIRED STRATEGY: {strategy}\n"
                    f"Language: {language}\n\n"
                    'Return JSON: {"alternative_explanation": "string", '
                    '"recovery_question": "string", "expected_answer": "string"}'
                )
                resp = await self.registry.nvidia.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=0.5,
                    max_tokens=700,
                    json_mode=True,
                )
                data = extract_json_object(resp.text)
                return RecoveryContent(
                    strategy=strategy,
                    alternative_explanation=str(data["alternative_explanation"]),
                    recovery_question=str(data["recovery_question"]),
                    expected_answer=str(data.get("expected_answer") or expected_answer),
                )
            except (ProviderError, ValueError, KeyError):
                pass

        return self._deterministic_recovery(
            strategy=strategy,
            concept_label=concept_label,
            expected_answer=expected_answer,
            misconception_desc=misconception_desc,
        )

    @staticmethod
    def _deterministic_recovery(
        *,
        strategy: str,
        concept_label: str,
        expected_answer: str,
        misconception_desc: str,
    ) -> RecoveryContent:
        templates = {
            "real_world_analogy": (
                f"Think of {concept_label} like an everyday situation — for instance, sharing a pizza equally or calculating a shopping discount. "
                f"Notice how the real outcome matches '{expected_answer}', not just the label inside the question."
            ),
            "step_by_step": (
                f"Let's break {concept_label} into 3 small steps: (1) Identify what is given, "
                f"(2) Apply the exact rule/relationship, (3) Verify the result arrives at '{expected_answer}'."
            ),
            "visual_explanation": (
                f"Picture a clean 100-square grid or labeled box diagram for {concept_label}. "
                f"Shade only the part representing '{expected_answer}' to see the relationship clearly."
            ),
            "worked_example": (
                f"Worked guide for {concept_label}: Start from the key rule, substitute values carefully, "
                f"and check the units/sign. That path leads directly to '{expected_answer}'."
            ),
            "prerequisite_revision": (
                f"Before finishing {concept_label}, let's refresh its building block: {misconception_desc} "
                f"Once that foundation clicks, '{expected_answer}' becomes intuitive."
            ),
            "guided_problem_solving": (
                f"Guided hint for {concept_label}: First ask yourself what the question is asking for, "
                f"then check which key idea points to '{expected_answer}'."
            ),
            "simpler_explanation": (
                f"In simple terms, {concept_label} boils down to this core idea: {expected_answer}."
            ),
        }
        return RecoveryContent(
            strategy=strategy,
            alternative_explanation=templates[strategy],
            recovery_question=f"Using this {strategy.replace('_', ' ')}, explain or state the correct answer for '{concept_label}':",
            expected_answer=expected_answer,
        )
