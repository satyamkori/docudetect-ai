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

## 4. Always-On Public Cloud Deployment (Accessible to Anyone)

GitHub Pages (`https://satyamkori.github.io/docudetect-ai/`) only hosts static frontend assets. To make the full platform (FastAPI + PostgreSQL + ML + RAG) accessible 24/7 to external users from one public HTTPS URL:

### Option A: 1-Click Free-Tier Render Blueprint (`render.yaml` + `Dockerfile.lite`)
1. Push/connect `satyamkori/docudetect-ai` on [Render](https://render.com) → **New Blueprint Instance** (or click the **Deploy to Render** button in `README.md`).
2. Render automatically reads `render.yaml`, provisions a free managed PostgreSQL database (`docudetect-db`), builds `Dockerfile.lite` (~197 MB runtime RAM, fitting inside Render's 512 MB free tier with the pre-trained `Stylometric+TFIDF+XGBoost-isotonic` text detector, Tesseract OCR, OpenCV ELA/FFT image forensics, TF-IDF RAG, and ReportLab PDF export), and exposes a permanent `https://docudetect-ai.onrender.com` URL.
3. Optional: add `GEMINI_API_KEY` in Render Environment Variables for live Google Gemini RAG explanations.
4. Share either the Render URL directly or `https://satyamkori.github.io/docudetect-ai/?api=https://your-service.onrender.com/api`.

### Option B: Hugging Face Spaces (Free 16 GB RAM Docker Space)
1. Create a new **Docker Space** on Hugging Face Spaces and push this repository (`Dockerfile` at root defaults to `PORT=7860`).
2. Set Space Secrets: `SECRET_KEY`, optional `GEMINI_API_KEY`, and `DATABASE_URL` (or persistent storage SQLite).
3. Your full app + API runs 24/7 at `https://<username>-docudetect-ai.hf.space`.
