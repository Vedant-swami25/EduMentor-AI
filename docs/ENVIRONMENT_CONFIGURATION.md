# EduMentorAI — Complete Environment Configuration Reference

Backend config loader: `backend/app/core/config.py` (reads `<root>/.env`, then `backend/.env`).  
Template file: `.env.example` (**placeholders only — never commit real values**).

## Application
- `APP_NAME=EduMentorAI`
- `APP_ENV=development` (`production` disables localhost CORS and enables HSTS)
- `DEBUG=true` (`false` disables `/docs`, `/redoc`, and masks internal errors)
- `FRONTEND_URL=http://localhost:3000`

## Database & Auth
- `DATABASE_URL` — Neon pooled PostgreSQL URL (app runtime)
- `DATABASE_URL_UNPOOLED` — Neon direct URL (Alembic migrations)
- `JWT_SECRET` — minimum 32 chars (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `JWT_ALGORITHM=HS256`
- `ACCESS_TOKEN_EXPIRE_MINUTES=60`
- `REFRESH_TOKEN_EXPIRE_DAYS=30`
- `RESET_TOKEN_EXPIRE_MINUTES=60`

## AI Providers & Cost Protection
- `NVIDIA_API_KEY`, `NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1`, `NVIDIA_MODEL=nvidia/nemotron-3-ultra-550b-a55b` *(locked primary brain)*
- `MISTRAL_API_KEY`, `MISTRAL_BASE_URL=https://api.mistral.ai/v1`, `MISTRAL_OCR_MODEL=mistral-ocr-4-1`, `MISTRAL_EMBEDDING_MODEL=mistral-embed`, `MISTRAL_EMBEDDING_DIM=1024`, `MISTRAL_CHAT_MODEL=mistral-small-latest`, `MISTRAL_OCR_ENABLED=false`
- `GROQ_API_KEY`, `GROQ_BASE_URL=https://api.groq.com/openai/v1`, `GROQ_MODEL=llama-3.3-70b-versatile`
- `GEMINI_API_KEY`, `GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta`, `GEMINI_TTS_MODEL=gemini-3.8-flash-tts`, `GEMINI_TTS_FALLBACK_MODEL=gemini-3.8-flash-lite-tts`, `GEMINI_TTS_ENABLED=false`, `GEMINI_TTS_FREE_TIER_ONLY=true`, `GEMINI_TTS_FREE_TIER_CONFIRMED=false`, `GEMINI_TTS_AUTO_PAID_FALLBACK=false`, `GEMINI_TTS_MAX_RPM=5`, `GEMINI_TTS_MAX_RPD=50`, `GEMINI_TTS_MAX_SEGMENT_CHARS=1200`, `GEMINI_TTS_DEFAULT_VOICE=Kore`
- `AI_REQUEST_TIMEOUT_SECONDS=90`, `AI_MAX_RETRIES=2`, `AI_MAX_DAILY_REQUESTS=200`, `AI_MAX_OCR_PAGES_PER_DOC=50`, `AI_MAX_ESTIMATED_DAILY_COST_USD=2.00`

## RAG, Storage & Video
- `RAG_CHUNK_SIZE_TOKENS=450`, `RAG_CHUNK_OVERLAP_TOKENS=75`, `RAG_TOP_K=6`, `RAG_SIMILARITY_THRESHOLD=0.25`
- `STORAGE_BACKEND=local`, `LOCAL_STORAGE_ROOT=D:\EduMentorAI`, `MAX_UPLOAD_SIZE_MB=50`
- `VIDEO_WIDTH=1280`, `VIDEO_HEIGHT=720`, `VIDEO_FPS=15`, `VIDEO_MAX_SEGMENT_SECONDS=600`, `AVATAR_DEFAULT_ID=ananya_2d`, `FFMPEG_PATH=ffmpeg`
- Future R2 placeholders (unused when `STORAGE_BACKEND=local`): `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_ENDPOINT`

## Frontend (`frontend/.env.local`)
- `NEXT_PUBLIC_API_URL=http://localhost:8000` (never put DB/AI secrets here!)
