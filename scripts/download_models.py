"""Idempotent local model downloader for EduMentorAI (TTS + STT).

Downloads public weights once into a persistent directory (default:
``D:\\EduMentorAI\\models`` on Windows when present, else ``/app/models`` or
``./models`` — always overridden by ``MODEL_CACHE_DIR``).

- Never overwrites valid existing files.
- Never requires Hugging Face tokens for public models.
- Skips browser-only ONNX duplicates for Mithi v1 Edge to save storage.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

MITHI_REPO_ID = "Oomni/mithi-v1-edge"
MITHI_REQUIRED_FILES = (
    "config.json",
    "decoder.safetensors",
    "writer.safetensors",
    "voices.safetensors",
    "indic_encoder/config.json",
    "indic_encoder/model.safetensors",
    "indic_encoder/old2new.npy",
    "indic_encoder/spiece.model",
    "run.py",
)

WHISPER_REPO_ID = "Systran/faster-whisper-small"
WHISPER_REQUIRED_FILES = (
    "config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.txt",
)


def default_model_root() -> Path:
    env_dir = os.environ.get("MODEL_CACHE_DIR")
    if env_dir:
        return Path(env_dir)
    win_root = Path(r"D:\EduMentorAI\models")
    if os.name == "nt" and win_root.parent.exists():
        return win_root
    return Path("/app/models") if Path("/app").exists() else Path("models")


def _all_present(base: Path, files: tuple[str, ...]) -> bool:
    return all((base / rel).is_file() and (base / rel).stat().st_size > 0 for rel in files)


def _dir_size_mb(path: Path) -> float:
    if not path.exists():
        return 0.0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / (1024 * 1024)


def download_mithi(root: Path, force: bool = False) -> Path:
    target = root / "tts" / "mithi-v1-edge"
    if not force and _all_present(target, MITHI_REQUIRED_FILES):
        print(f"[SKIP] Mithi v1 Edge already complete at {target} ({_dir_size_mb(target):.2f} MB)")
        return target
    target.mkdir(parents=True, exist_ok=True)
    print(f"[DOWNLOAD] {MITHI_REPO_ID} -> {target}")
    snapshot_download(
        repo_id=MITHI_REPO_ID,
        local_dir=str(target),
        ignore_patterns=["onnx/*"],
    )
    print(f"[OK] Mithi v1 Edge ready at {target} ({_dir_size_mb(target):.2f} MB)")
    return target


def download_whisper(root: Path, force: bool = False) -> Path:
    target = root / "stt" / "whisper-small"
    if not force and _all_present(target, WHISPER_REQUIRED_FILES):
        print(f"[SKIP] Whisper Small already complete at {target} ({_dir_size_mb(target):.2f} MB)")
        return target
    target.mkdir(parents=True, exist_ok=True)
    print(f"[DOWNLOAD] {WHISPER_REPO_ID} -> {target}")
    snapshot_download(
        repo_id=WHISPER_REPO_ID,
        local_dir=str(target),
    )
    print(f"[OK] Whisper Small ready at {target} ({_dir_size_mb(target):.2f} MB)")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Download local EduMentorAI TTS & STT weights.")
    parser.add_argument("--model-dir", type=Path, default=default_model_root())
    parser.add_argument("--only", choices=("all", "tts", "stt"), default="all")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    root: Path = args.model_dir
    root.mkdir(parents=True, exist_ok=True)
    print(f"MODEL_CACHE_DIR = {root}")

    if args.only in ("all", "tts"):
        download_mithi(root, force=args.force)
    if args.only in ("all", "stt"):
        download_whisper(root, force=args.force)

    print(f"\nTotal local model storage: {_dir_size_mb(root):.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
