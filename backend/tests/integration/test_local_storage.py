from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.services.storage.file_service import FileService
from app.services.storage.local_adapter import LocalStorageAdapter
from app.services.storage.paths import REQUIRED_LOCAL_DIRS, validate_storage_key

SAMPLE_PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
    b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
    b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>endobj\n"
    b"%%EOF\n"
)


async def _register_user(client: AsyncClient, email: str, name: str) -> tuple[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    prof = await client.get("/api/v1/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof.status_code == 200
    return token, prof.json()["id"]


def test_d_drive_structure_exists():
    root = Path(settings.LOCAL_STORAGE_ROOT)
    assert str(root).upper().startswith("D:\\"), f"Storage root must be on D:, got {root}"
    assert root.exists() and root.is_dir()

    adapter = LocalStorageAdapter(root_path=str(root))
    assert adapter.root_path == root.resolve()

    for rel in REQUIRED_LOCAL_DIRS:
        p = root / Path(*rel.split("/"))
        assert p.exists() and p.is_dir(), f"Missing required directory: {p}"


def test_directory_traversal_and_absolute_keys_rejected():
    for bad_key in (
        "",
        "   ",
        "../secret.pdf",
        "uploads/../../Windows/win.ini",
        "/etc/passwd",
        r"C:\Windows\System32\cmd.exe",
        r"D:\EduMentorAI\uploads\a.pdf",
        "uploads/bad\x00name.pdf",
    ):
        with pytest.raises(ValueError):
            validate_storage_key(bad_key)

    adapter = LocalStorageAdapter(root_path=settings.LOCAL_STORAGE_ROOT)
    with pytest.raises(ValueError):
        adapter._resolve_key("uploads/../../../outside.txt")


@pytest.mark.asyncio
async def test_pdf_upload_download_isolation_delete_on_d_drive(client: AsyncClient):
    root = Path(settings.LOCAL_STORAGE_ROOT)
    c_repo_storage = Path(__file__).resolve().parents[2] / "storage"
    before_c_files = set(c_repo_storage.rglob("*")) if c_repo_storage.exists() else set()

    token_a, user_a_id = await _register_user(client, "student_a@example.com", "Student A")
    token_b, _ = await _register_user(client, "student_b@example.com", "Student B")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Storage status reports local READY without leaking raw drive path
    status_res = await client.get("/api/v1/files/storage/status", headers=headers_a)
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["backend"] == "local"
    assert status_body["status"] == "READY"
    assert status_body["root_accessible"] is True
    assert "D:\\" not in str(status_body)

    # 2. Unauthenticated upload/access rejected
    unauth = await client.post(
        "/api/v1/files/upload",
        files={"file": ("notes.pdf", SAMPLE_PDF_BYTES, "application/pdf")},
    )
    assert unauth.status_code == 401

    # 3. Executable & MIME-mismatch uploads blocked
    exe_res = await client.post(
        "/api/v1/files/upload",
        headers=headers_a,
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert exe_res.status_code == 400

    mismatch_res = await client.post(
        "/api/v1/files/upload",
        headers=headers_a,
        files={"file": ("fake.pdf", b"hello", "text/plain")},
    )
    assert mismatch_res.status_code == 400

    # 4. Student A uploads a valid PDF
    upload_res = await client.post(
        "/api/v1/files/upload",
        headers=headers_a,
        files={"file": ("Sample Biology Notes.pdf", SAMPLE_PDF_BYTES, "application/pdf")},
    )
    assert upload_res.status_code == 201, upload_res.text
    meta = upload_res.json()
    file_id = meta["id"]
    storage_key = meta["storage_key"]

    assert meta["user_id"] == user_a_id
    assert meta["original_filename"] == "Sample Biology Notes.pdf"
    assert meta["file_category"] == "document_pdf"
    assert meta["mime_type"] == "application/pdf"
    assert meta["file_size"] == len(SAMPLE_PDF_BYTES)
    assert meta["storage_backend"] == "local"
    assert meta["availability_status"] == "available"
    assert storage_key.startswith(f"uploads/documents/pdf/{user_a_id}/")
    assert "D:" not in storage_key and "\\" not in storage_key

    # 5. Physically exists on D:\EduMentorAI and matches bytes
    physical_path = root / Path(*storage_key.split("/"))
    assert physical_path.exists() and physical_path.is_file()
    assert physical_path.read_bytes() == SAMPLE_PDF_BYTES

    # 6. Verify no uploaded files were written to backend/storage on C:
    after_c_files = set(c_repo_storage.rglob("*")) if c_repo_storage.exists() else set()
    assert after_c_files == before_c_files

    # 7. Authenticated retrieval by owner succeeds
    dl_res = await client.get(f"/api/v1/files/{file_id}/download", headers=headers_a)
    assert dl_res.status_code == 200
    assert dl_res.content == SAMPLE_PDF_BYTES
    assert dl_res.headers.get("x-content-type-options") == "nosniff"
    assert "attachment" in dl_res.headers.get("content-disposition", "")

    # 8. Unauthorized access by Student B is denied (metadata, download, delete)
    assert (await client.get(f"/api/v1/files/{file_id}", headers=headers_b)).status_code == 404
    assert (
        await client.get(f"/api/v1/files/{file_id}/download", headers=headers_b)
    ).status_code == 404
    assert (await client.delete(f"/api/v1/files/{file_id}", headers=headers_b)).status_code == 404
    assert physical_path.exists()  # Still untouched!

    # 9. Processing artifact write & cleanup on D:
    adapter = LocalStorageAdapter(root_path=str(root))
    temp_key = f"processing/temporary_files/{file_id}/chunk.tmp"
    await adapter.upload_file(temp_key, __import__("io").BytesIO(b"temp"), "text/plain")
    temp_path = root / Path(*temp_key.split("/"))
    assert temp_path.exists()
    removed = await adapter.cleanup_prefix(f"processing/temporary_files/{file_id}")
    assert removed == 1
    assert not temp_path.exists()

    # 10. Owner deletes file -> removed from D: & marked deleted in DB
    del_res = await client.delete(f"/api/v1/files/{file_id}", headers=headers_a)
    assert del_res.status_code == 200
    assert del_res.json()["availability_status"] == "deleted"
    assert not physical_path.exists()

    # Deleted file is no longer downloadable or listed
    assert (await client.get(f"/api/v1/files/{file_id}", headers=headers_a)).status_code == 404
    list_res = await client.get("/api/v1/files", headers=headers_a)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 0

    # Clean up empty user subdirectory on D: left by the test
    if physical_path.parent.exists() and not any(physical_path.parent.iterdir()):
        physical_path.parent.rmdir()


@pytest.mark.asyncio
async def test_db_failure_rolls_back_physical_file_no_orphan(test_session):
    root = Path(settings.LOCAL_STORAGE_ROOT)
    adapter = LocalStorageAdapter(root_path=str(root))
    service = FileService(test_session, storage=adapter)
    service.repo.create = AsyncMock(side_effect=RuntimeError("simulated DB failure"))

    user_id: UUID = uuid4()
    with pytest.raises(RuntimeError, match="simulated DB failure"):
        await service.save_upload(
            user_id=user_id,
            filename="orphan_check.pdf",
            content_type="application/pdf",
            content=SAMPLE_PDF_BYTES,
        )

    # Confirm no orphaned file remains for this user on D:
    user_dir = root / "uploads" / "documents" / "pdf" / str(user_id)
    if user_dir.exists():
        assert list(user_dir.iterdir()) == []
        user_dir.rmdir()
