# Single-container full-stack Dockerfile for Hugging Face Spaces, Render, Railway, or Cloud Run
FROM node:20-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.11-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libtesseract-dev \
    libgl1 \
    libglib2.0-0 \
    libpq-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --default-timeout=180 --retries=5 --index-url https://download.pytorch.org/whl/cpu \
    torch==2.6.0 torchvision==0.21.0

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --default-timeout=180 --retries=5 -r requirements.txt

COPY backend/ .
COPY --from=frontend-builder /frontend/dist /app/static_frontend

# Run as non-root uid 1000 with writable storage/models/cache for Hugging Face Spaces
RUN useradd -m -u 1000 appuser \
    && mkdir -p /app/storage/uploads /app/storage/reports /app/storage/rag_index /app/models \
    && chown -R appuser:appuser /app

USER appuser
ENV HOME=/home/appuser \
    HF_HOME=/home/appuser/.cache/huggingface \
    PORT=7860

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
