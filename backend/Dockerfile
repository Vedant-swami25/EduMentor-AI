# EduMentorAI Backend — Portable Self-Hosted Voice & Local OCR Container
# CPU baseline by default (zero baked model weights, zero baked secrets).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MODEL_CACHE_DIR=/app/models \
    LOCAL_STORAGE_ROOT=/app/storage

# System dependencies:
# - tesseract-ocr (eng + hin) for local scanned PDF/image OCR
# - ffmpeg for audio normalization & 16:9 lesson video composition
# - libsndfile1, espeak-ng, libgl1, libglib2.0-0 for local TTS/STT & OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-hin \
    libsndfile1 \
    espeak-ng \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Pin torch<2.15 (spacy-curated-transformers / misaki[en] require torch.jit.script)
# Separate cached layers keep rebuilds fast and exclude dev-only tools (pytest/ruff/mypy) from runtime image.
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install --default-timeout=120 --retries 5 "torch==2.14.0" --index-url https://download.pytorch.org/whl/cpu
RUN grep -vE '^(pytest|ruff|mypy)' requirements.txt > /tmp/requirements-runtime.txt \
    && pip install --default-timeout=120 --retries 5 -r /tmp/requirements-runtime.txt \
    && rm -f /tmp/requirements-runtime.txt \
    && python -m spacy download en_core_web_sm

# Separate layer for Devanagari typography (Noto Sans/Serif Devanagari) so Python deps stay cached
RUN apt-get update && apt-get install -y --no-install-recommends \
    fontconfig \
    fonts-noto-core \
    && fc-cache -f \
    && rm -rf /var/lib/apt/lists/*

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

# Create persistent mount targets
RUN mkdir -p /app/models/tts /app/models/stt /app/storage/uploads /app/storage/generated /app/storage/processing /app/storage/logs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
