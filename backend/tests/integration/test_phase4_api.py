"""Phase 4 end-to-end API integration tests:
- Checkpoints (hides expected_answer)
- Wrong answer -> Misconception -> 3-attempt Recovery -> needs_revision + prerequisite
- Assessment unlock enforcement (403 until lesson completed & checkpoints attempted)
- Client score manipulation blocked (422)
- Idempotent duplicate submission
- Multi-signal Topic Mastery & Misconception Log
- Cross-student ownership isolation (404)
"""
from __future__ import annotations

import json

import pytest
from httpx import AsyncClient

from app.ai.providers.base_provider import ProviderResponse, ProviderUsage
from app.ai.providers.nvidia_provider import NvidiaProvider


async def _signup_and_onboard(client: AsyncClient, email: str) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Phase 4 Student",
            "email": email,
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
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


@pytest.mark.asyncio
async def test_phase4_full_adaptive_loop_security_and_assessments(
    client: AsyncClient, monkeypatch
):
    fake_lesson = json.dumps(
        {
            "lesson_title": "Percentage Basics",
            "learning_objectives": ["Compute percentage of a quantity"],
            "prerequisite_knowledge": ["Fractions and decimals"],
            "introduction": "Percentage means per hundred.",
            "main_concepts": [{"title": "Percentage", "explanation": "Divide by 100 and multiply."}],
            "step_by_step_explanations": [],
            "examples": ["20% of 200 is 40"],
            "real_world_applications": ["Shopping discounts"],
            "common_mistakes": ["Confusing rate with value"],
            "knowledge_check_questions": [
                {
                    "question": "What is 20% of 200?",
                    "options": ["40", "20", "10", "100"],
                    "answer_hint": "40",
                }
            ],
            "summary": ["20% of 200 equals 40."],
            "suggested_next_topic": "Profit and Loss",
        }
    )

    async def fake_nvidia_generate(self, *args, **kwargs):
        return ProviderResponse(
            text=fake_lesson,
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=40, output_tokens=60),
        )

    monkeypatch.setattr(NvidiaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(NvidiaProvider, "generate", fake_nvidia_generate)

    # Ensure evaluator/recovery uses deterministic fallback cleanly
    from app.ai.learning import answer_evaluator, question_generator, recovery_engine

    async def _no_llm_fail(*args, **kwargs):
        raise ValueError("skip llm in test")

    token_a = await _signup_and_onboard(client, "p4_a@example.com")
    token_b = await _signup_and_onboard(client, "p4_b@example.com")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Unauthorized blocked
    assert (await client.get("/api/v1/learning/mastery")).status_code == 401
    assert (await client.get("/api/v1/assessments")).status_code == 401

    # 2. Generate lesson & checkpoints (expected_answer must NOT leak)
    lres = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=hdr_a,
        json={"topic": "Percentage", "mode": "basic_overview", "language": "en"},
    )
    assert lres.status_code == 200
    lesson_id = lres.json()["data"]["lesson_id"]

    cpres = await client.post(f"/api/v1/learning/checkpoints/{lesson_id}/generate", headers=hdr_a)
    assert cpres.status_code == 200
    cp = cpres.json()[0]
    assert "expected_answer" not in cp

    # Turn off LLM inside evaluation/recovery/question gen so deterministic paths run cleanly
    monkeypatch.setattr(answer_evaluator.AnswerEvaluator, "_eval_with_nemotron", _no_llm_fail)
    monkeypatch.setattr(recovery_engine.RecoveryEngine, "build_recovery", recovery_engine.RecoveryEngine.build_recovery)
    monkeypatch.setattr(NvidiaProvider, "is_configured", property(lambda _self: False))
    _ = question_generator

    # 3. Create lesson-linked assessment BEFORE completing lesson -> MUST BE LOCKED (403)
    ares = await client.post(
        "/api/v1/assessments",
        headers=hdr_a,
        json={
            "topic": "Percentage",
            "assessment_type": "final_topic",
            "difficulty": "medium",
            "lesson_id": lesson_id,
            "question_count": 5,
            "marks_per_question": 2,
        },
    )
    assert ares.status_code == 201, ares.text
    assessment = ares.json()
    aid = assessment["id"]
    assert assessment["unlocked"] is False
    assert assessment["status"] == "locked"
    assert all("expected_answer" not in q for q in assessment["questions"])

    # Unlock bypass attempt rejected (403)
    assert (await client.post(f"/api/v1/assessments/{aid}/start", headers=hdr_a)).status_code == 403

    # 4. Submit wrong checkpoint answer -> triggers misconception + recovery attempt 1
    r1 = await client.post(
        "/api/v1/learning/responses",
        headers=hdr_a,
        json={"checkpoint_id": cp["id"], "answer_text": "20", "language": "en"},
    )
    assert r1.status_code == 200, r1.text
    b1 = r1.json()
    assert b1["evaluation"]["correctness_status"] == "incorrect"
    assert b1["misconception"] is not None
    rec = b1["recovery"]
    assert rec["attempt_number"] == 1
    assert rec["max_attempts"] == 3

    # Exhaust attempts 1, 2, 3 with wrong answers -> needs_revision + prerequisite
    cur_rec = rec
    for expected_num in (1, 2, 3):
        rr = await client.post(
            "/api/v1/learning/recovery",
            headers=hdr_a,
            json={
                "session_id": cur_rec["session_id"],
                "attempt_id": cur_rec["attempt_id"],
                "student_answer": "wrong guess xyz",
                "language": "en",
            },
        )
        assert rr.status_code == 200, rr.text
        rb = rr.json()
        if expected_num < 3:
            assert rb["status"] == "active"
            assert rb["next_recovery"]["strategy"] != cur_rec["strategy"]
            cur_rec = rb["next_recovery"]
        else:
            assert rb["status"] == "needs_revision"
            assert rb["prerequisite_recommendation"] is not None
            assert rb["next_recovery"] is None

    # 5. Complete lesson -> assessment now unlocks!
    comp = await client.post(f"/api/v1/teaching/lessons/{lesson_id}/complete", headers=hdr_a)
    assert comp.status_code == 200

    started = await client.post(f"/api/v1/assessments/{aid}/start", headers=hdr_a)
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"

    # 6. Score manipulation attempt rejected (422)
    tampered = await client.post(
        f"/api/v1/assessments/{aid}/submit",
        headers=hdr_a,
        json={"answers": {}, "idempotency_key": "tamper-1", "total_score": 999},
    )
    assert tampered.status_code == 422

    # 7. Legitimate submit + idempotent duplicate submit
    q0_id = assessment["questions"][0]["id"]
    sub1 = await client.post(
        f"/api/v1/assessments/{aid}/submit",
        headers=hdr_a,
        json={"answers": {q0_id: "40"}, "idempotency_key": "idem-key-1234"},
    )
    assert sub1.status_code == 200, sub1.text
    assert sub1.json()["was_duplicate"] is False

    sub2 = await client.post(
        f"/api/v1/assessments/{aid}/submit",
        headers=hdr_a,
        json={"answers": {q0_id: "40"}, "idempotency_key": "idem-key-1234"},
    )
    assert sub2.status_code == 200
    assert sub2.json()["was_duplicate"] is True
    assert sub2.json()["id"] == sub1.json()["id"]

    # 8. Cross-student isolation: Student B gets 404 everywhere
    assert (await client.get(f"/api/v1/assessments/{aid}", headers=hdr_b)).status_code == 404
    assert (await client.post(f"/api/v1/assessments/{aid}/start", headers=hdr_b)).status_code == 404
    assert (
        await client.post(
            "/api/v1/learning/responses",
            headers=hdr_b,
            json={"checkpoint_id": cp["id"], "answer_text": "40", "language": "en"},
        )
    ).status_code == 404

    # 9. Mastery, Misconceptions & AUTOMATIC roadmap refresh after assessment
    prog = await client.get("/api/v1/student/progress", headers=hdr_a)
    assert prog.status_code == 200
    assert prog.json()["mastery"]["summary_counts"]["needs_revision"] >= 1
    assert len(prog.json()["recovery_history"]) == 1

    misc = await client.get("/api/v1/student/misconceptions", headers=hdr_a)
    assert misc.status_code == 200
    assert len(misc.json()["misconceptions"]) >= 1

    hist = await client.get("/api/v1/student/learning-history", headers=hdr_a)
    assert hist.status_code == 200
    assert any(e["event_type"] == "roadmap_updated" for e in hist.json()["events"])
