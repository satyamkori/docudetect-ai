# DocuDetect AI — Deployment & Operations Guide

## 1. Local Development Deployment

### Backend (FastAPI + Python 3.11+)
```bash
cd docudetect-ai/backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux / macOS: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
uvicorn app.main:app --reload --port 8000
```

> **Note on OCR:** For scanned PDFs and image text extraction, install the Tesseract binary (`apt install tesseract-ocr` on Linux, or UB Mannheim installer on Windows) or install `paddleocr`.

### Frontend (React + Vite)
```bash
cd docudetect-ai/frontend
npm install
npm run dev
```

---

## 2. Docker Compose Production Stack (PostgreSQL + Backend + Frontend)

1. Configure environment secrets:
   ```bash
   cp .env.example .env
   # Set a strong SECRET_KEY (e.g. openssl rand -hex 32)
   # Optionally set GEMINI_API_KEY (or OPENAI_API_KEY) for live RAG LLM explanations
   ```
2. Launch all services:
   ```bash
   docker compose up --build -d
   ```
3. Access:
   - Web UI: `http://localhost:3000`
   - FastAPI OpenAPI Docs: `http://localhost:8000/docs`

---

## 3. Training & Mounting Calibrated ML Models

DocuDetect AI refuses to fabricate AI probabilities when trained models are absent (`model_status: "unavailable"`). To enable calibrated scoring:

### Text Detector (`models/text_detector/`)
```bash
cd docudetect-ai/backend
python -m ml.train_text_detector \
  --dataset-source hf_hc3 \
  --max-samples 6000 \
  --backbone roberta-base \
  --calibration-method isotonic \
  --output-dir models/text_detector
```
To test generalization on an unseen generator from a JSONL dataset (`{"text": "...", "label": 0|1, "generator": "..."}`):
```bash
python -m ml.train_text_detector \
  --dataset-source jsonl \
  --data-path data/corpus.jsonl \
  --unseen-generator claude-3 \
  --output-dir models/text_detector
```

### Image Detector (`models/image_detector/`)
Organize images under `data/images/{train,val,test}/{real,synthetic}` (and optionally `data/images/unseen_generator/{real,synthetic}`):
```bash
python -m ml.train_image_detector \
  --data-dir data/images \
  --arch efficientnet_b0 \
  --epochs 10 \
  --output-dir models/image_detector
```

Evaluation outputs (`evaluation_metrics.json`) report **Precision, Recall, F1, ROC-AUC, False-Positive Rate, Brier Score, Expected Calibration Error (ECE)**, and unseen-generator metrics.

---

## 4. Hugging Face Spaces (Docker Space) Deployment

1. Create a new **Docker Space** on Hugging Face Spaces.
2. Push the `docudetect-ai` repository with a single combined `Dockerfile` or deploy `backend` + built `frontend/dist` served via FastAPI `StaticFiles`, setting:
   - `SECRET_KEY` (Space Secret)
   - `GEMINI_API_KEY` (Space Secret, optional)
   - `DATABASE_URL` (managed Postgres connection string or persistent `/data/docudetect.db` volume)
3. Mount trained artifacts under `/app/models/text_detector` and `/app/models/image_detector` or pull them at startup from a private HF Model repo.
