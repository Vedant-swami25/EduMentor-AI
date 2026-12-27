"""Centralized storage key, directory, and upload validation rules.

All storage keys are POSIX-style **relative paths** (e.g.
``uploads/documents/pdf/<user_id>/<uuid>.pdf``). Absolute drive paths such as
``D:\\`` are NEVER stored in database records or returned to clients, ensuring
a seamless future migration to Cloudflare R2, Backblaze B2, or any S3-compatible
storage backend.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from uuid import UUID, uuid4

REQUIRED_LOCAL_DIRS: tuple[str, ...] = (
    "uploads/documents/pdf",
    "uploads/documents/ppt",
    "uploads/documents/docx",
    "uploads/documents/txt",
    "uploads/images",
    "uploads/audio",
    "uploads/other",
    "generated/videos",
    "generated/audio",
    "generated/images",
    "generated/diagrams",
    "generated/reports",
    "processing/extracted_text",
    "processing/temporary_files",
    "processing/thumbnails",
    "processing/intermediate_files",
    "avatars/models",
    "avatars/animations",
    "avatars/assets",
    "exports",
    "logs",
    "backups",
)

# Dangerous executable / script extensions are always rejected
BLOCKED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".exe",
        ".dll",
        ".msi",
        ".bat",
        ".cmd",
        ".com",
        ".ps1",
        ".psm1",
        ".sh",
        ".bash",
        ".zsh",
        ".vbs",
        ".js",
        ".mjs",
        ".cjs",
        ".jar",
        ".py",
        ".pyc",
        ".php",
        ".rb",
        ".pl",
        ".scr",
        ".pif",
        ".hta",
        ".reg",
        ".app",
        ".dmg",
        ".elf",
        ".bin",
    }
)


@dataclass(frozen=True)
class UploadRule:
    category: str
    relative_dir: str
    allowed_mimes: frozenset[str]


ALLOWED_UPLOAD_RULES: dict[str, UploadRule] = {
    ".pdf": UploadRule(
        category="document_pdf",
        relative_dir="uploads/documents/pdf",
        allowed_mimes=frozenset({"application/pdf"}),
    ),
    ".ppt": UploadRule(
        category="document_ppt",
        relative_dir="uploads/documents/ppt",
        allowed_mimes=frozenset({"application/vnd.ms-powerpoint"}),
    ),
    ".pptx": UploadRule(
        category="document_ppt",
        relative_dir="uploads/documents/ppt",
        allowed_mimes=frozenset(
            {
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "application/vnd.ms-powerpoint",
            }
        ),
    ),
    ".doc": UploadRule(
        category="document_docx",
        relative_dir="uploads/documents/docx",
        allowed_mimes=frozenset({"application/msword"}),
    ),
    ".docx": UploadRule(
        category="document_docx",
        relative_dir="uploads/documents/docx",
        allowed_mimes=frozenset(
            {
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/msword",
            }
        ),
    ),
    ".txt": UploadRule(
        category="document_txt",
        relative_dir="uploads/documents/txt",
        allowed_mimes=frozenset({"text/plain", "text/markdown"}),
    ),
    ".png": UploadRule(
        category="image",
        relative_dir="uploads/images",
        allowed_mimes=frozenset({"image/png"}),
    ),
    ".jpg": UploadRule(
        category="image",
        relative_dir="uploads/images",
        allowed_mimes=frozenset({"image/jpeg", "image/jpg"}),
    ),
    ".jpeg": UploadRule(
        category="image",
        relative_dir="uploads/images",
        allowed_mimes=frozenset({"image/jpeg", "image/jpg"}),
    ),
    ".webp": UploadRule(
        category="image",
        relative_dir="uploads/images",
        allowed_mimes=frozenset({"image/webp"}),
    ),
    ".mp3": UploadRule(
        category="audio",
        relative_dir="uploads/audio",
        allowed_mimes=frozenset({"audio/mpeg", "audio/mp3"}),
    ),
    ".wav": UploadRule(
        category="audio",
        relative_dir="uploads/audio",
        allowed_mimes=frozenset({"audio/wav", "audio/x-wav", "audio/wave"}),
    ),
    ".m4a": UploadRule(
        category="audio",
        relative_dir="uploads/audio",
        allowed_mimes=frozenset({"audio/mp4", "audio/x-m4a", "audio/m4a"}),
    ),
}

_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_UNSAFE_FILENAME_CHARS = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]+')


def sanitize_filename(filename: str) -> str:
    """Sanitize a user-supplied filename for safe DB display and HTTP headers."""
    # Strip any directory components supplied by client
    base = filename.replace("\\", "/").split("/")[-1].strip()
    cleaned = _UNSAFE_FILENAME_CHARS.sub("_", base).strip(". ")
    if not cleaned:
        return "file"
    return cleaned[:200]


def validate_upload_file(filename: str, content_type: str | None) -> tuple[str, str, UploadRule]:
    """Validate extension, executable blocklist, and MIME type.

    Returns ``(sanitized_original_name, normalized_ext, UploadRule)``.
    Raises ``ValueError`` with a clear user-safe message on violation.
    """
    sanitized = sanitize_filename(filename)
    dot_idx = sanitized.rfind(".")
    if dot_idx == -1:
        raise ValueError("File must have a valid extension.")

    ext = sanitized[dot_idx:].lower()
    if ext in BLOCKED_EXTENSIONS:
        raise ValueError(f"Executable or script files ('{ext}') are not allowed.")

    rule = ALLOWED_UPLOAD_RULES.get(ext)
    if rule is None:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_RULES.keys()))
        raise ValueError(f"Unsupported file extension '{ext}'. Allowed: {allowed}")

    normalized_mime = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized_mime not in rule.allowed_mimes:
        raise ValueError(
            f"MIME type '{normalized_mime or 'unknown'}' does not match file extension '{ext}'."
        )

    return sanitized, ext, rule


def validate_storage_key(key: str) -> str:
    """Strictly validate a relative POSIX storage key to prevent traversal attacks."""
    if not key or not key.strip():
        raise ValueError("Storage key cannot be empty.")
    if "\x00" in key:
        raise ValueError("Storage key contains invalid null byte.")
    if key.startswith("/") or key.startswith("\\"):
        raise ValueError("Storage key must be relative, not absolute.")
    if _WINDOWS_DRIVE_RE.match(key):
        raise ValueError("Storage key must not include a drive letter.")

    normalized = key.replace("\\", "/")
    parts = normalized.split("/")
    for part in parts:
        if part in {"", ".", ".."}:
            raise ValueError(f"Invalid path segment in storage key: '{part}'")

    pure = PurePosixPath(*parts)
    if pure.is_absolute():
        raise ValueError("Storage key must be relative.")
    return pure.as_posix()


def build_upload_storage_key(
    rule: UploadRule,
    owner_id: UUID,
    ext: str,
) -> tuple[str, str]:
    """Generate ``(stored_filename, relative_storage_key)`` using a collision-safe UUID."""
    stored_filename = f"{uuid4().hex}{ext}"
    key = validate_storage_key(f"{rule.relative_dir}/{owner_id}/{stored_filename}")
    return stored_filename, key


def build_processing_key(subdir: str, file_id: UUID, filename: str) -> str:
    """Build a relative storage key inside ``processing/<subdir>/<file_id>/``."""
    allowed_subdirs = {"extracted_text", "temporary_files", "thumbnails", "intermediate_files"}
    if subdir not in allowed_subdirs:
        raise ValueError(f"Invalid processing subdirectory: '{subdir}'")
    safe_name = sanitize_filename(filename)
    return validate_storage_key(f"processing/{subdir}/{file_id}/{safe_name}")


def build_generated_key(subdir: str, owner_id: UUID, ext: str) -> tuple[str, str]:
    """Build ``(stored_filename, relative_storage_key)`` inside ``generated/<subdir>/<owner_id>/``."""
    allowed_subdirs = {"videos", "audio", "images", "diagrams", "reports"}
    if subdir not in allowed_subdirs:
        raise ValueError(f"Invalid generated media subdirectory: '{subdir}'")
    safe_ext = ext if ext.startswith(".") else f".{ext}"
    if safe_ext.lower() in BLOCKED_EXTENSIONS:
        raise ValueError(f"Extension '{safe_ext}' is blocked.")
    stored_filename = f"{uuid4().hex}{safe_ext.lower()}"
    key = validate_storage_key(f"generated/{subdir}/{owner_id}/{stored_filename}")
    return stored_filename, key
