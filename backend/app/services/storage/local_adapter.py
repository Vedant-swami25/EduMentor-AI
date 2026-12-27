from __future__ import annotations

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

import aiofiles

from app.services.storage.interface import FileMetadata, StorageService
from app.services.storage.paths import REQUIRED_LOCAL_DIRS, validate_storage_key


class LocalStorageAdapter(StorageService):
    """Centralized local filesystem adapter (configured to ``D:\\EduMentorAI``).

    Security & reliability guarantees:
    - All keys are strictly validated as relative POSIX paths.
    - Every resolved path is verified to remain strictly inside ``self.root_path``
      to prevent directory traversal and symlink escapes.
    - Writes are atomic via a temporary file placed inside
      ``<root>/processing/temporary_files`` (never touching the C: drive),
      followed by ``os.replace``.
    - Temp files are removed on any failure to avoid partial/corrupted files.
    """

    def __init__(self, root_path: str) -> None:
        if not root_path or not str(root_path).strip():
            raise ValueError("LOCAL_STORAGE_ROOT must be configured for LocalStorageAdapter.")
        self.root_path = Path(root_path).resolve()
        self.ensure_structure()

    def ensure_structure(self) -> None:
        """Idempotently create the centralized EduMentorAI directory hierarchy."""
        self.root_path.mkdir(parents=True, exist_ok=True)
        for rel_dir in REQUIRED_LOCAL_DIRS:
            target = (self.root_path / rel_dir).resolve()
            if not self._is_within_root(target):
                raise ValueError(f"Directory escapes storage root: {rel_dir}")
            target.mkdir(parents=True, exist_ok=True)

    def _is_within_root(self, candidate: Path) -> bool:
        try:
            candidate.relative_to(self.root_path)
            return True
        except ValueError:
            return False

    def _resolve_key(self, key: str) -> tuple[str, Path]:
        safe_key = validate_storage_key(key)
        candidate = (self.root_path / Path(*safe_key.split("/"))).resolve()
        if not self._is_within_root(candidate) or candidate == self.root_path:
            raise ValueError("Storage key attempts to escape the configured storage root.")
        return safe_key, candidate

    async def upload_file(
        self,
        key: str,
        file: BinaryIO,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> FileMetadata:
        safe_key, target_path = self._resolve_key(key)
        target_path.parent.mkdir(parents=True, exist_ok=True)

        temp_dir = self.root_path / "processing" / "temporary_files"
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_path = temp_dir / f".upload_{uuid4().hex}.tmp"

        content = file.read()
        size = len(content)

        try:
            async with aiofiles.open(temp_path, "wb") as tmp_file:
                await tmp_file.write(content)
            os.replace(temp_path, target_path)
        except Exception:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            raise

        stat = target_path.stat()
        return FileMetadata(
            key=safe_key,
            size=size,
            content_type=content_type,
            etag=f"{stat.st_mtime_ns:x}-{stat.st_size:x}",
            last_modified=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        )

    async def delete_file(self, key: str) -> bool:
        _, target_path = self._resolve_key(key)
        if not target_path.exists() or not target_path.is_file():
            return False
        target_path.unlink()
        return True

    async def get_file(self, key: str) -> BinaryIO | None:
        _, target_path = self._resolve_key(key)
        if not target_path.exists() or not target_path.is_file():
            return None
        return open(target_path, "rb")

    async def get_file_info(self, key: str) -> FileMetadata | None:
        safe_key, target_path = self._resolve_key(key)
        if not target_path.exists() or not target_path.is_file():
            return None
        stat = target_path.stat()
        return FileMetadata(
            key=safe_key,
            size=stat.st_size,
            content_type="application/octet-stream",
            etag=f"{stat.st_mtime_ns:x}-{stat.st_size:x}",
            last_modified=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        )

    async def generate_presigned_url(
        self,
        key: str,
        expiration: int = 3600,
        method: str = "GET",
    ) -> str | None:
        # Local files are private and never exposed directly by URL; served via authenticated API.
        return None

    async def file_exists(self, key: str) -> bool:
        _, target_path = self._resolve_key(key)
        return target_path.exists() and target_path.is_file()

    async def cleanup_prefix(self, prefix: str) -> int:
        safe_prefix, target_dir = self._resolve_key(prefix)
        if not safe_prefix.startswith("processing/"):
            raise ValueError("cleanup_prefix is restricted to the 'processing/' namespace.")
        if not target_dir.exists():
            return 0
        if target_dir.is_file():
            target_dir.unlink()
            return 1

        removed = 0
        for item in target_dir.rglob("*"):
            if item.is_file():
                item.unlink(missing_ok=True)
                removed += 1
        shutil.rmtree(target_dir, ignore_errors=True)
        return removed
