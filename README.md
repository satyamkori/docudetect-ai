# DocuDetect AI — Document Authenticity & AI Content Forensics Platform

**Live Full-Stack App (24/7 Cloud):** [https://docudetect-ai.onrender.com/](https://docudetect-ai.onrender.com/)  
**Live GitHub Pages UI:** [https://satyamkori.github.io/docudetect-ai/](https://satyamkori.github.io/docudetect-ai/)  
**Deploy Your Own Copy:** [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/satyamkori/docudetect-ai) • [Architecture](ARCHITECTURE.md) • [Cloud & Local Deployment Guide](DEPLOYMENT.md)  
**Local Docker Stack:** `http://localhost:3000/` (Frontend) • `http://localhost:8000/docs` (FastAPI Swagger)

**DocuDetect AI** is a modular, explainable AI document forensics platform for analyzing documents (PDF, DOCX, TXT, JPG, JPEG, PNG, scanned documents, and mixed text+image documents) for signals associated with AI-generated writing, synthetic imagery, and structural/metadata anomalies.

> **Epistemic Principle:** Automated AI detectors are probabilistic pattern-recognition systems—**not proof of authorship**. DocuDetect AI separates **observable features** from **model inferences**, reports calibrated probabilities and uncertainty bounds when trained models are loaded, and explicitly marks unscored modules as **unavailable** rather than fabricating scores.

---

## Core Capabilities

1. **Multi-Format Ingestion & OCR Pipeline**
   - Magic-byte validated ingestion for **PDF** (`PyMuPDF`), **DOCX** (`python-docx`), **TXT**, and **Images** (`JPG/JPEG/PNG`).
   - Automatic scanned-PDF detection (pages with sparse native text trigger OCR via `Tesseract` or `PaddleOCR`).
   - Embedded image extraction from PDFs and DOCX archives with deduplication and safe size/dimension limits.

2. **Calibrated AI Text Detection & Mixed-Content Analysis**
   - Paragraph and sentence segmentation with per-paragraph classification (`human_associated`, `ai_associated`, `mixed_or_uncertain`) and document-level mixed-content profiling (not a naive unweighted average).
   - Feature & model pipeline supporting **DistilBERT / RoBERTa / DeBERTa** fine-tuned classifiers, **Sentence-Transformer** embeddings, **TF-IDF**, **GPT-2 perplexity & burstiness** stylometrics, and an **XGBoost** meta-classifier with **Isotonic / Platt probability calibration**.
   - Evaluation suite reporting **Precision, Recall, F1-Score, ROC-AUC, False-Positive Rate (FPR), Expected Calibration Error (ECE)**, and **unseen-generator generalization**.

3. **AI-Generated Image Forensics & Detection**
   - Transfer-learning image classifier pipeline (**EfficientNet-B0**, **ViT**, or **Custom Residual CNN**) with augmentation (JPEG recompression, resize, crop) and unseen-generator evaluation.
   - Always extracts observable Computer Vision forensics: **EXIF/software tags**, **Error Level Analysis (ELA)** residuals, **2D FFT high-frequency radial ratio**, **Laplacian noise variance**, and **RGB channel correlation**.

4. **Document Forensic Metadata Analysis**
   - Inspects PDF Producer/Creator, XMP/Info timestamps (`CreationDate`, `ModDate`), author fields, font diversity/embedding anomalies, incremental revision markers, DOCX core properties, and style inconsistencies.
   - Strictly separates **Observable Metadata** from **Inferred Observations**.

5. **Evidence-Grounded RAG & LLM Explanations**
   - **LangChain + Sentence-Transformers + FAISS** vector store (with lexical TF-IDF fallback) indexed over peer-reviewed detection literature, calibration methodology, image forensics research, and user-uploaded **Institutional AI Usage Policies**.
   - Generates grounded explanations using **Google Gemini** (`google-genai`), **OpenAI**, or **Ollama**—citing only retrieved sources and actual observed features, with deterministic template fallback when no LLM key is configured.

6. **Modern SaaS Dashboard & Downloadable PDF Reports**
   - **React + TypeScript + Tailwind CSS + Framer Motion + Recharts** with Light/Dark themes and all 9 views (Landing, Auth, Dashboard, Upload, Processing, Detailed Report, History, Methodology, Settings).
   - Downloadable forensic **PDF Reports** generated via ReportLab.

---

## Project Structure

```text
docudetect-ai/
├── ARCHITECTURE.md
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── app/
│   │   ├── api/routes/         # FastAPI endpoints (auth, documents, dashboard, rag, settings, health)
│   │   ├── core/               # Config, JWT/Argon2 security, logging
│   │   ├── db/                 # SQLAlchemy models & session (PostgreSQL + SQLite dev fallback)
│   │   ├── schemas/            # Pydantic v2 request/response contracts
│   │   └── services/           # Ingestion, OCR, forensics, text/image ML, RAG, LLM, PDF report
│   ├── ml/                     # Training, calibration, and evaluation pipelines
│   ├── rag_corpus/             # Curated forensic/detection knowledge base + sample policy
│   └── tests/                  # Pytest unit and integration test suite
└── frontend/                   # React + Vite + Tailwind + Framer Motion + Recharts UI
```

---

## Quick Start

### Option A: Docker Compose (Recommended Full Stack)

```bash
cp .env.example .env
# Optional: set GEMINI_API_KEY in .env for live Gemini RAG explanations
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`

### Option B: Local Development (Backend + Frontend)

#### 1. Backend Setup (Python 3.11+)

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# Copy environment config (uses SQLite automatically if DATABASE_URL is not Postgres)
cp ../.env.example .env

# Run API server
uvicorn app.main:app --reload --port 8000
```

#### 2. Train & Evaluate ML Models (Optional / Required for Live Model Scores)

Without trained model artifacts in `backend/models/`, DocuDetect AI runs safely with `model_status: "unavailable"` (extracting real stylometrics, CV signal forensics, metadata, and RAG explanations without fabricating scores).

To train and evaluate the text and image detectors on real datasets:

```bash
cd backend

# Train text detector on Hugging Face datasets (e.g. HC3 / RAID / custom JSONL)
python -m ml.train_text_detector --dataset-source hf_hc3 --max-samples 4000 --backbone distilbert-base-uncased

# Evaluate on held-out split & unseen generator split
python -m ml.evaluate_text_detector --model-dir models/text_detector

# Train image detector (EfficientNet-B0 / ViT) on real vs synthetic image folders or HF dataset
python -m ml.train_image_detector --data-dir data/images --arch efficientnet_b0 --epochs 8

# Evaluate image detector including unseen generator folder
python -m ml.evaluate_image_detector --model-dir models/image_detector --data-dir data/images
```

#### 3. Frontend Setup (Node.js 20+)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Running Tests

```bash
# Backend tests
cd backend
pytest -v

# Frontend typecheck & production build
cd frontend
npm run build
```
