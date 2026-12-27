"""Phase 5 unit tests: Concept Graph traversal & topological order,
4-scenario intelligent time management, and Adaptive Priority Engine.
"""
from __future__ import annotations

from uuid import uuid4

from app.ai.intelligence.concept_graph import ConceptGraphService, ConceptNode
from app.ai.intelligence.priority_engine import (
    classify_time_scenario,
    compute_concept_priority,
)


def test_concept_graph_prerequisites_and_topological_order():
    ratio_id, pct_id, pnl_id = uuid4(), uuid4(), uuid4()
    nodes = {
        pnl_id: ConceptNode(
            id=pnl_id,
            code="PNL",
            name="Profit and Loss",
            description="",
            subject_code="MATH",
            subject_name="Math",
            chapter_name="Commercial Math",
            topic_name="Profit and Loss",
            order_idx=2,
            prerequisites=[pct_id],
        ),
        ratio_id: ConceptNode(
            id=ratio_id,
            code="RATIO",
            name="Ratio",
            description="",
            subject_code="MATH",
            subject_name="Math",
            chapter_name="Commercial Math",
            topic_name="Ratio",
            order_idx=0,
            dependents=[pct_id],
        ),
        pct_id: ConceptNode(
            id=pct_id,
            code="PCT",
            name="Percentage",
            description="",
            subject_code="MATH",
            subject_name="Math",
            chapter_name="Commercial Math",
            topic_name="Percentage",
            order_idx=1,
            prerequisites=[ratio_id],
            dependents=[pnl_id],
        ),
    }

    upstream = ConceptGraphService.get_all_prerequisites(nodes, pnl_id)
    assert pct_id in upstream
    assert ratio_id in upstream

    topo = ConceptGraphService.topological_order(nodes)
    assert topo.index(ratio_id) < topo.index(pct_id) < topo.index(pnl_id)


def test_time_management_all_four_scenarios():
    vl = classify_time_scenario(available_minutes=15, estimated_needed_minutes=60)
    assert vl.scenario == "very_limited"
    assert "postponed" in vl.guidance.lower()

    lim = classify_time_scenario(available_minutes=45, estimated_needed_minutes=60)
    assert lim.scenario == "limited"
    assert lim.needs_priority_choice is True
    assert "exam_prep" in lim.suggested_options

    suf = classify_time_scenario(available_minutes=60, estimated_needed_minutes=60)
    assert suf.scenario == "sufficient"
    assert suf.needs_priority_choice is False

    ab = classify_time_scenario(available_minutes=120, estimated_needed_minutes=60)
    assert ab.scenario == "abundant"
    assert ab.needs_priority_choice is False


def test_priority_engine_prefers_revision_prerequisite_over_locked_advanced():
    pct_score, pct_cat, pct_reason = compute_concept_priority(
        concept_name="Percentage",
        learning_status="needs_revision",
        is_weak_subject=True,
        is_strong_subject=False,
        dependents_count=1,
        unresolved_prereqs=[],
        open_misconceptions=1,
    )
    pnl_score, pnl_cat, pnl_reason = compute_concept_priority(
        concept_name="Profit and Loss",
        learning_status="not_started",
        is_weak_subject=True,
        is_strong_subject=False,
        dependents_count=0,
        unresolved_prereqs=["Percentage"],
        open_misconceptions=0,
    )
    mastered_score, mastered_cat, _ = compute_concept_priority(
        concept_name="Ratio",
        learning_status="mastered",
        is_weak_subject=False,
        is_strong_subject=False,
        dependents_count=1,
        unresolved_prereqs=[],
        open_misconceptions=0,
    )

    assert pct_cat == "needs_revision"
    assert pct_score > pnl_score > mastered_score
    assert mastered_cat == "mastered"
    assert "Percentage" in pct_reason
    assert "pending" in pnl_reason
