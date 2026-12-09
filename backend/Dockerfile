FROM python:3.11-slim

WORKDIR /app

# System dependencies for PyMuPDF, OpenCV, Tesseract OCR, and PostgreSQL client
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libtesseract-dev \
    libgl1 \
    libglib2.0-0 \
    libpq-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch wheels (>=2.6 required by transformers 5.x)
RUN pip install --no-cache-dir --default-timeout=180 --retries=5 --index-url https://download.pytorch.org/whl/cpu \
    torch==2.6.0 torchvision==0.21.0

COPY requirements.txt .
RUN pip install --no-cache-dir --default-timeout=180 --retries=5 -r requirements.txt
RUN pip install --no-cache-dir "email-validator>=2.2.0"

COPY . .

RUN mkdir -p /app/storage/uploads /app/storage/reports /app/storage/rag_index /app/models

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
