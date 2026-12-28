"""Verify offline readiness of local TTS (Mithi v1 Edge), STT (Whisper Small),
and local OCR (Tesseract eng+hin) without making any network calls.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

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


def dir_size_mb(path: Path) -> float:
    if not path.exists():
        return 0.0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / (1024 * 1024)


def check_files(label: str, base: Path, required: tuple[str, ...]) -> bool:
    missing = [rel for rel in required if not ((base / rel).is_file() and (base / rel).stat().st_size > 0)]
    if missing:
        print(f"[FAIL] {label} at {base} — missing/empty: {', '.join(missing)}")
        return False
    print(f"[OK]   {label} at {base} ({dir_size_mb(base):.2f} MB)")
    return True


def check_tesseract() -> bool:
    exe = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
    if not exe:
        for cand in (
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            "/usr/bin/tesseract",
        ):
            if Path(cand).is_file():
                exe = cand
                break
    if not exe:
        print("[FAIL] Tesseract executable not found.")
        return False
    print(f"[OK]   Tesseract executable: {exe}")

    td_dirs = [
        Path(os.environ["TESSDATA_DIR"]) if os.environ.get("TESSDATA_DIR") else None,
        Path(r"D:\EduMentorAI\processing\tessdata"),
        Path(exe).resolve().parent / "tessdata",
    ]
    langs: set[str] = set()
    for d in td_dirs:
        if d and d.is_dir():
            for f in d.glob("*.traineddata"):
                if f.stem != "osd":
                    langs.add(f.stem)
    ok = "eng" in langs and "hin" in langs
    status = "OK" if ok else "WARN"
    print(f"[{status}]   OCR languages detected: {sorted(langs)} (required: eng, hin)")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify local EduMentorAI model & OCR assets.")
    parser.add_argument("--model-dir", type=Path, default=default_model_root())
    args = parser.parse_args()

    root: Path = args.model_dir
    print(f"Checking local model cache: {root}\n")
    ok_tts = check_files("Mithi v1 Edge (TTS)", root / "tts" / "mithi-v1-edge", MITHI_REQUIRED_FILES)
    ok_stt = check_files("Whisper Small (STT)", root / "stt" / "whisper-small", WHISPER_REQUIRED_FILES)
    ok_ocr = check_tesseract()

    print(f"\nTotal model storage: {dir_size_mb(root):.2f} MB")
    return 0 if (ok_tts and ok_stt and ok_ocr) else 1


if __name__ == "__main__":
    sys.exit(main())
