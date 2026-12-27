import pytest
from httpx import AsyncClient


def _auth_headers(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}


async def _signup(
    client: AsyncClient,
    email: str = "aarav@example.com",
    password: str = "StrongPass123",
    name: str = "Aarav Sharma",
) -> dict:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_auth_full_lifecycle(client: AsyncClient):
    # Signup
    tokens = await _signup(client)
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    # Duplicate email returns 409
    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Duplicate",
            "email": "aarav@example.com",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
        },
    )
    assert dup.status_code == 409

    # Protected route rejects missing token
    unauth = await client.get("/api/v1/auth/profile")
    assert unauth.status_code == 401

    # Protected route accepts valid access token
    profile = await client.get(
        "/api/v1/auth/profile", headers=_auth_headers(tokens["access_token"])
    )
    assert profile.status_code == 200
    assert profile.json()["email"] == "aarav@example.com"

    # Invalid login returns 401
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@example.com", "password": "StrongPass123"},
    )
    assert login.status_code == 200
    login_tokens = login.json()

    # Refresh rotates token and revokes old one persistently
    refreshed = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()

    reused = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_tokens["refresh_token"]},
    )
    assert reused.status_code == 401

    # Logout persistently revokes refresh token
    logout_res = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200

    after_logout = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401

    # Logout with empty body also succeeds cleanly
    empty_logout = await client.post("/api/v1/auth/logout")
    assert empty_logout.status_code == 200


@pytest.mark.asyncio
async def test_forgot_and_reset_password_workflow(client: AsyncClient):
    await _signup(client, email="maya@example.com", password="OldPassword1")

    # Unknown email does not leak account existence
    unknown = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert unknown.status_code == 200
    assert unknown.json()["reset_token"] is None
    assert unknown.json()["delivery_mode"] == "dev_only_no_email_sent"

    # Known email gets dev-only token stored hashed in DB
    forgot = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "maya@example.com"},
    )
    assert forgot.status_code == 200
    reset_token = forgot.json()["reset_token"]
    assert reset_token is not None

    # Invalid token rejected
    bad_reset = await client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": "not-a-real-token",
            "password": "NewPassword1",
            "confirm_password": "NewPassword1",
        },
    )
    assert bad_reset.status_code == 400

    # Valid token resets password
    good_reset = await client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": reset_token,
            "password": "NewPassword1",
            "confirm_password": "NewPassword1",
        },
    )
    assert good_reset.status_code == 200

    # Token is single-use
    replay = await client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": reset_token,
            "password": "AnotherPassword1",
            "confirm_password": "AnotherPassword1",
        },
    )
    assert replay.status_code == 400

    # Old password fails, new password works
    old_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "maya@example.com", "password": "OldPassword1"},
    )
    assert old_login.status_code == 401

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "maya@example.com", "password": "NewPassword1"},
    )
    assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_curriculum_boards_and_state_aware_subjects(client: AsyncClient):
    boards_res = await client.get("/api/v1/curriculum/boards")
    assert boards_res.status_code == 200
    boards = boards_res.json()
    board_codes = {b["code"] for b in boards}
    board_names = {b["name"] for b in boards}
    assert "ICSE" in board_codes
    assert "ICSE" in board_names
    assert "CISCE" not in board_codes
    assert "CISCE" not in board_names

    states_res = await client.get("/api/v1/curriculum/states")
    assert states_res.status_code == 200
    assert any(s["code"] == "MH" for s in states_res.json())

    # Dynamic subjects differ by class, board, and state
    cbse_10 = (await client.get("/api/v1/curriculum/subjects?class_level=10&board=CBSE")).json()
    icse_10 = (await client.get("/api/v1/curriculum/subjects?class_level=10&board=ICSE")).json()
    mh_10 = (
        await client.get("/api/v1/curriculum/subjects?class_level=10&board=STATE_BOARD&state=MH")
    ).json()
    ka_10 = (
        await client.get("/api/v1/curriculum/subjects?class_level=10&board=STATE_BOARD&state=KA")
    ).json()
    cbse_1 = (await client.get("/api/v1/curriculum/subjects?class_level=1&board=CBSE")).json()

    assert {s["name"] for s in cbse_10} != {s["name"] for s in icse_10}
    assert {s["name"] for s in cbse_10} != {s["name"] for s in cbse_1}
    assert any(s["name"] == "Marathi" for s in mh_10)
    assert any(s["name"] == "Kannada" for s in ka_10)
    assert not any(s["name"] == "Marathi" for s in ka_10)

    # Full hierarchy: Subject -> Chapter -> Topic -> Concept -> Prerequisite
    chapters_res = await client.get("/api/v1/curriculum/subjects/CBSE_10_SCI/chapters")
    assert chapters_res.status_code == 200
    chapters = chapters_res.json()
    assert len(chapters) >= 1
    assert chapters[0]["is_sample"] is True

    topics_res = await client.get(f"/api/v1/curriculum/chapters/{chapters[0]['id']}/topics")
    assert topics_res.status_code == 200
    topics = topics_res.json()
    assert len(topics) >= 1

    concepts_res = await client.get(f"/api/v1/curriculum/topics/{topics[0]['id']}/concepts")
    assert concepts_res.status_code == 200
    concepts = concepts_res.json()
    photosynthesis = next(c for c in concepts if c["name"] == "Photosynthesis")

    prereq_res = await client.get(f"/api/v1/curriculum/concepts/{photosynthesis['id']}/prerequisites")
    assert prereq_res.status_code == 200
    assert any(p["code"] == "AUTOTROPHIC" for p in prereq_res.json())

    # Unknown subject returns 404
    missing = await client.get("/api/v1/curriculum/subjects/NONEXISTENT/chapters")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_onboarding_end_to_end_journey_cbse(client: AsyncClient):
    tokens = await _signup(client, email="rohan@example.com")
    headers = _auth_headers(tokens["access_token"])

    # Onboarding not yet completed
    status_res = await client.get("/api/v1/students/profile/onboarding-status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["onboarding_completed"] is False

    # Overlapping strong/weak subjects must be rejected
    bad_overlap = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={
            "education_level": "class_10",
            "board": "CBSE",
            "subjects": ["CBSE_10_MATH", "CBSE_10_SCI"],
            "strong_subjects": ["CBSE_10_MATH"],
            "weak_subjects": ["CBSE_10_MATH"],
        },
    )
    assert bad_overlap.status_code == 422

    # Valid Class 10 CBSE onboarding
    create_res = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={
            "education_level": "class_10",
            "board": "CBSE",
            "subjects": ["CBSE_10_MATH", "CBSE_10_SCI", "CBSE_10_ENG"],
            "strong_subjects": ["CBSE_10_MATH"],
            "weak_subjects": ["CBSE_10_SCI"],
            "theme_preference": "dark",
        },
    )
    assert create_res.status_code == 201, create_res.text
    profile = create_res.json()
    assert profile["board"] == "CBSE"
    assert profile["strong_subjects"] == ["CBSE_10_MATH"]
    assert profile["weak_subjects"] == ["CBSE_10_SCI"]
    assert profile["theme_preference"] == "dark"
    assert profile["onboarding_completed"] is True

    # Dashboard returns real persisted profile, subjects, and learning events
    dash_res = await client.get("/api/v1/students/dashboard", headers=headers)
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["user_name"] == "Aarav Sharma"
    assert dash["total_subjects"] == 3
    assert dash["strong_count"] == 1
    assert dash["weak_count"] == 1
    assert len(dash["recent_activity"]) >= 2

    # Update theme preference
    patch_res = await client.patch(
        "/api/v1/students/profile",
        headers=headers,
        json={"theme_preference": "light"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["theme_preference"] == "light"


@pytest.mark.asyncio
async def test_onboarding_state_board_requires_state(client: AsyncClient):
    tokens = await _signup(client, email="priya@example.com")
    headers = _auth_headers(tokens["access_token"])

    # Missing state rejected
    missing_state = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={
            "education_level": "class_10",
            "board": "STATE_BOARD",
            "subjects": ["SB_MH_10_MAR"],
        },
    )
    assert missing_state.status_code == 422

    # Valid state board succeeds
    ok = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={
            "education_level": "class_10",
            "board": "STATE_BOARD",
            "board_region": "MH",
            "subjects": ["SB_MH_10_SCI", "SB_MH_10_MAR"],
            "strong_subjects": ["SB_MH_10_SCI"],
            "weak_subjects": ["SB_MH_10_MAR"],
        },
    )
    assert ok.status_code == 201
    assert ok.json()["board_region"] == "MH"


@pytest.mark.asyncio
async def test_onboarding_others_special_case(client: AsyncClient):
    tokens = await _signup(client, email="alex@example.com")
    headers = _auth_headers(tokens["access_token"])

    # Providing board/subjects for "others" must fail validation
    invalid = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={
            "education_level": "others",
            "board": "CBSE",
            "subjects": ["CBSE_10_MATH"],
        },
    )
    assert invalid.status_code == 422

    # Clean "others" onboarding succeeds with no board/state/subjects
    valid = await client.post(
        "/api/v1/students/profile",
        headers=headers,
        json={"education_level": "others"},
    )
    assert valid.status_code == 201
    body = valid.json()
    assert body["education_level"] == "others"
    assert body["board"] is None
    assert body["board_region"] is None
    assert body["subjects"] == []
    assert body["strong_subjects"] == []
    assert body["weak_subjects"] == []
    assert body["onboarding_completed"] is True
