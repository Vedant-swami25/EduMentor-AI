from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import BinaryIO


@dataclass
class FileMetadata:
    """Provider-agnostic metadata returned by a StorageService adapter."""

    key: str
    size: int
    content_type: str
    etag: str | None = None
    last_modified: str | None = None


class StorageService(ABC):
    """Abstract storage contract implemented by LocalStorageAdapter and future cloud adapters.

    All application services (documents, processing, video, avatars, exports) must
    depend strictly on this interface and use relative POSIX storage keys so that
    swapping to R2StorageAdapter, BackblazeStorageAdapter, or any S3-compatible
    adapter later requires only configuration changes.
    """

    @abstractmethod
    async def upload_file(
        self,
        key: str,
        file: BinaryIO,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> FileMetadata:
        """Persist a file under the relative storage key."""

    @abstractmethod
    async def delete_file(self, key: str) -> bool:
        """Delete a file by relative storage key. Returns True if removed."""

    @abstractmethod
    async def get_file(self, key: str) -> BinaryIO | None:
        """Open a binary stream for reading the stored file, or None if missing."""

    @abstractmethod
    async def get_file_info(self, key: str) -> FileMetadata | None:
        """Return metadata for a stored object without reading its contents."""

    @abstractmethod
    async def generate_presigned_url(
        self,
        key: str,
        expiration: int = 3600,
        method: str = "GET",
    ) -> str | None:
        """Return a presigned URL (cloud adapters) or None (private local storage)."""

    @abstractmethod
    async def file_exists(self, key: str) -> bool:
        """Return True if the file exists at the given storage key."""

    @abstractmethod
    async def cleanup_prefix(self, prefix: str) -> int:
        """Delete all files under a relative prefix (e.g. temporary processing files)."""

    def ensure_structure(self) -> None:
        """Optional hook for local adapters to prepare directory hierarchies."""
        return None
