"""Phase 5 end-to-end integration tests:
- Concept Graph & Concept Detail endpoints
- New student roadmap, limited/very_limited time modes, dynamic roadmap updates
  after graded evidence, learning history, subject progress & cross-student isolation.
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.learning.learning_state_service import LearningStateService
from app.db.models import User


async def _signup_and_onboard(client: AsyncClient, email: str) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Phase 5 Student",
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
async def test_phase5_concept_graph_roadmap_updates_and_isolation(
    client: AsyncClient, test_session: AsyncSession
):
    token_a = await _signup_and_onboard(client, "p5_a@example.com")
    token_b = await _signup_and_onboard(client, "p5_b@example.com")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Unauthorized blocked
    assert (await client.get("/api/v1/concepts/graph")).status_code == 401
    assert (await client.get("/api/v1/student/roadmap")).status_code == 401

    # 2. Concept graph loads real seeded curriculum concepts & prerequisite edges
    gres = await client.get("/api/v1/concepts/graph", headers=hdr_a)
    assert gres.status_code == 200, gres.text
    gbody = gres.json()
    assert gbody["total_concepts"] >= 1
    first_id = gbody["nodes"][0]["id"]

    cdet = await client.get(f"/api/v1/concepts/{first_id}", headers=hdr_a)
    assert cdet.status_code == 200
    assert "all_upstream_prerequisites" in cdet.json()

    # 3. Initial roadmap for new student with no learning history
    rm1 = await client.get("/api/v1/student/roadmap?available_minutes_per_day=10", headers=hdr_a)
    assert rm1.status_code == 200, rm1.text
    b1 = rm1.json()
    assert b1["time_plan"]["scenario"] == "very_limited"
    assert any(i["postponed"] for i in b1["items"]) or len(b1["items"]) <= 1

    # 4. Record multi-signal mastery + poor concept evidence for Student A ONLY
    user_a = (await test_session.execute(select(User).where(User.email == "p5_a@example.com"))).scalar_one()
    svc = LearningStateService(test_session)
    await svc.record_event(
        user_id=user_a.id,
        concept_label="Percentage",
        subject_code="MATH",
        source_type="checkpoint",
        score=0.0,
        max_score=2.0,
        correctness_status="incorrect",
    )
    await svc.record_event(
        user_id=user_a.id,
        concept_label="Percentage",
        subject_code="MATH",
        source_type="assessment",
        score=0.0,
        max_score=2.0,
        correctness_status="incorrect",
    )
    await test_session.commit()

    # 5. Roadmap dynamically updates & prioritizes Percentage for revision
    rm2 = await client.post(
        "/api/v1/student/roadmap/refresh",
        headers=hdr_a,
        json={"available_minutes_per_day": 60, "priority_mode": "revision"},
    )
    assert rm2.status_code == 200, rm2.text
    b2 = rm2.json()
    assert b2["version"] >= 2
    assert b2["recommended_next"]["concept_label"] == "Percentage"
    assert b2["recommended_next"]["action"] == "revise"

    # 6. History, next, recommendations, subject progress & cross-student isolation
    hist_a = await client.get("/api/v1/student/learning-history", headers=hdr_a)
    assert hist_a.status_code == 200
    assert any(e["event_type"] == "roadmap_updated" for e in hist_a.json()["events"])

    nxt_a = await client.get("/api/v1/student/roadmap/next", headers=hdr_a)
    assert nxt_a.status_code == 200
    assert nxt_a.json()["recommended_next"]["concept_label"] == "Percentage"

    recs_a = await client.get("/api/v1/student/roadmap/recommendations", headers=hdr_a)
    assert recs_a.status_code == 200
    assert len(recs_a.json()["recommendations"]) >= 1

    sp_a = await client.get("/api/v1/student/progress/subjects", headers=hdr_a)
    assert sp_a.status_code == 200
    assert len(sp_a.json()["subjects"]) >= 1

    # Student B must NOT see Student A's learning state or Percentage weakness
    st_b = await client.get("/api/v1/student/learning-state", headers=hdr_b)
    assert st_b.status_code == 200
    assert st_b.json()["concepts"] == []
