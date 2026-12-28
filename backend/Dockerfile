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

# Install CPU PyTorch separately so the image remains compact and portable
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r requirements.txt \
    && python -m spacy download en_core_web_sm

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

# Create persistent mount targets
RUN mkdir -p /app/models/tts /app/models/stt /app/storage/uploads /app/storage/generated /app/storage/processing /app/storage/logs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
