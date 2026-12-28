"""Integration tests for the Centralized Textbook Library & Copyright Guards."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import AsyncClient

from app.core.config import settings


async def _register_user(client: AsyncClient, email: str) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Library Tester",
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    return reg.json()["access_token"]


@pytest.mark.asyncio
async def test_textbook_discovery_filtering_and_board_names(client: AsyncClient):
    # 1. Sources distinguish verified vs registry_only
    s_res = await client.get("/api/v1/textbooks/sources")
    assert s_res.status_code == 200
    sources = s_res.json()
    src_map = {s["code"]: s for s in sources}
    assert src_map["ncert"]["integration_status"] == "verified"
    assert src_map["cisce_publications"]["board_code"] == "ICSE"
    assert src_map["cisce_publications"]["integration_status"] == "verified"
    assert src_map["maharashtra_balbharati"]["integration_status"] == "verified"
    assert src_map["gujarat_gsbstb"]["integration_status"] == "registry_only"

    # 2. CBSE Class 10 Mathematics (English)
    cbse = await client.get(
        "/api/v1/textbooks",
        params={"board": "CBSE", "class_level": 10, "subject": "Mathematics", "medium": "English"},
    )
    assert cbse.status_code == 200
    cb_items = cbse.json()["items"]
    assert len(cb_items) >= 1
    assert cb_items[0]["redistribution_allowed"] is False
    assert cb_items[0]["download_allowed"] is False
    book_id = cb_items[0]["id"]

    # 3. Chapter navigation for CBSE Class 10 Math
    ch_res = await client.get(f"/api/v1/textbooks/{book_id}/chapters")
    assert ch_res.status_code == 200
    chapters = ch_res.json()
    assert len(chapters) >= 1
    assert chapters[0]["title"] == "Real Numbers"

    # 4. ICSE discovery (never board_code == CISCE)
    icse = await client.get("/api/v1/textbooks", params={"board": "ICSE", "class_level": 10})
    assert icse.status_code == 200
    icse_items = icse.json()["items"]
    assert len(icse_items) >= 1
    assert all(b["board_code"] == "ICSE" for b in icse_items)
    assert any(b["access_type"] == "publisher_purchase_link" for b in icse_items)

    # 5. Maharashtra State Board Class 10 Marathi medium
    mh = await client.get(
        "/api/v1/textbooks",
        params={"board": "STATE_BOARD", "state": "MH", "class_level": 10, "medium": "Marathi"},
    )
    assert mh.status_code == 200
    mh_items = mh.json()["items"]
    assert len(mh_items) >= 1
    assert all(b["state_code"] == "MH" for b in mh_items)

    # 6. Registry-only state returns empty honestly (zero fabricated books)
    gj = await client.get("/api/v1/textbooks", params={"board": "STATE_BOARD", "state": "GJ"})
    assert gj.status_code == 200
    assert gj.json()["total"] == 0

    # 7. Embed check denies embedding for restricted NCERT books
    emb = await client.get(f"/api/v1/textbooks/{book_id}/embed-check")
    assert emb.status_code == 200
    assert emb.json()["embedding_allowed"] is False
    assert emb.json()["download_allowed"] is False


@pytest.mark.asyncio
async def test_copyright_download_guard_admin_acl_and_sync(
    client: AsyncClient, monkeypatch
):
    student_tok = await _register_user(client, "tb_student@example.com")
    admin_tok = await _register_user(client, "tb_admin@example.com")
    student_hdr = {"Authorization": f"Bearer {student_tok}"}
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "tb_admin@example.com")

    # 1. Unauthorized download of copyrighted NCERT textbook MUST return 403
    cbse = await client.get("/api/v1/textbooks", params={"board": "CBSE", "class_level": 10})
    ncert_id = cbse.json()["items"][0]["id"]
    dl_block = await client.get(f"/api/v1/textbooks/{ncert_id}/download", headers=student_hdr)
    assert dl_block.status_code == 403
    assert "not permitted" in dl_block.json()["detail"].lower()

    # 2. Student blocked from admin endpoints (403)
    s_admin = await client.post(
        "/api/v1/textbooks/admin/sources/maharashtra_balbharati/sync", headers=student_hdr
    )
    assert s_admin.status_code == 403

    # 3. Admin upserts duplicate external_key -> updates cleanly (no duplicate row)
    payload = {
        "source_code": "maharashtra_balbharati",
        "external_key": "auth-demo-book",
        "board_code": "STATE_BOARD",
        "state_code": "MH",
        "class_level": 10,
        "subject_name": "Demo Open Resource",
        "medium": "English",
        "title": "Authorized Test Reader Book",
        "source_name": "Balbharati",
        "official_source_url": "https://ebooks.ebalbharati.in/",
        "document_url": "https://ebooks.ebalbharati.in/sample.pdf",
        "access_type": "authorized_pdf",
        "copyright_status": "Explicit test permission",
        "redistribution_allowed": True,
        "embedding_allowed": True,
        "download_allowed": True,
        "availability_status": "available",
    }
    b1 = await client.post("/api/v1/textbooks/admin/books", headers=admin_hdr, json=payload)
    assert b1.status_code == 200
    b2 = await client.post(
        "/api/v1/textbooks/admin/books",
        headers=admin_hdr,
        json={**payload, "title": "Authorized Test Reader Book v2"},
    )
    assert b2.status_code == 200
    assert b2.json()["id"] == b1.json()["id"]  # Deduplicated!

    # Authorized textbook allows embed & download
    emb_ok = await client.get(f"/api/v1/textbooks/{b1.json()['id']}/embed-check")
    assert emb_ok.json()["embedding_allowed"] is True
    dl_ok = await client.get(f"/api/v1/textbooks/{b1.json()['id']}/download", headers=student_hdr)
    assert dl_ok.status_code == 200

    # 4. Policy-disabled sync skips honestly (never hits network)
    skip_sync = await client.post("/api/v1/textbooks/admin/sources/ncert/sync", headers=admin_hdr)
    assert skip_sync.status_code == 200
    assert skip_sync.json()["status"] == "skipped_policy"

    # 5. Broken source URL during permitted sync marks unavailable without deleting
    mock_client = AsyncMock()
    mock_client.head = AsyncMock(return_value=httpx.Response(404))
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.textbooks.service.httpx.AsyncClient", return_value=mock_client):
        sync_res = await client.post(
            "/api/v1/textbooks/admin/sources/maharashtra_balbharati/sync", headers=admin_hdr
        )
    assert sync_res.status_code == 200
    assert sync_res.json()["status"] == "partial"
    assert sync_res.json()["items_marked_unavailable"] >= 1

    # Record still exists (never silently deleted)
    still_there = await client.get(f"/api/v1/textbooks/{b1.json()['id']}")
    assert still_there.status_code == 200
    assert still_there.json()["availability_status"] == "unavailable"
