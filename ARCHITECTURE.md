# DocuDetect AI — System Architecture

## 1. High-Level Modular Architecture

```
+-------------------------------------------------------------------------+
|                       React + Tailwind Frontend                         |
|  Landing | Auth | Dashboard | Upload | Processing | Report | History    |
|  Methodology | Settings (Theme, Retention, Institutional AI Policies)     |
+------------------------------------+------------------------------------+
                                     | REST / JWT Bearer Auth
                                     v
+-------------------------------------------------------------------------+
|                         FastAPI Backend API                             |
|  Auth Routes | Document Routes | Dashboard | RAG & Policies | Settings  |
+----+--------------+---------------+--------------+---------------+------+
     |              |               |              |               |
     v              v               v              v               v
+----------+  +-----------+  +-------------+  +-----------+  +------------+
| Security |  | Document  |  | Forensics   |  | RAG & LLM |  | PDF Report |
| & File   |  | Processor |  | Service     |  | Service   |  | Generator  |
| Validator|  | + OCR     |  | (Metadata & |  | (FAISS +  |  | (ReportLab)|
| (Magic   |  | (PyMuPDF, |  |  Structure) |  |  Gemini)  |  |            |
|  Bytes)  |  |  DOCX)    |  |             |  |           |  |            |
+----------+  +-----+-----+  +-------------+  +-----------+  +------------+
                    |
        +-----------+-----------+
        |                       |
        v                       v
+-----------------+     +-----------------+
| Text Detection  |     | Image Detection |
| Service         |     | Service         |
| - Stylometrics  |     | - ELA / FFT /   |
| - Transformer + |     |   Noise Signals |
|   XGBoost +     |     | - EfficientNet  |
|   Calibration   |     |   / ViT / CNN   |
+-----------------+     +-----------------+
        |                       |
        +-----------+-----------+
                    v
+-------------------------------------------------------------------------+
|                Database Layer (PostgreSQL / SQLite Dev)                 |
|  users | documents | analysis_runs | paragraph_results | image_results  |
|  institutional_policies | audit_logs                                    |
+-------------------------------------------------------------------------+
```

## 2. Document Processing & Detection Pipeline

1. **Upload & Validation (`file_validator.py`)**:
   - Verifies file size (`MAX_UPLOAD_MB`), filename sanitization, and **magic bytes** (PDF `%PDF-`, ZIP/DOCX `PK\x03\x04` + internal `[Content_Types].xml`, PNG `\x89PNG`, JPEG `\xff\xd8\xff`, UTF-8 validity for TXT).
   - Rejects mismatched MIME/extensions, encrypted/corrupt archives, and excessive zip-expansion ratios.
   - Stores uploads in user-scoped temporary storage and tracks `expires_at` for privacy-aware retention cleanup.

2. **Extraction & OCR (`document_processor.py`, `ocr_service.py`)**:
   - **PDF**: Extracts native text per page via `PyMuPDF` (`fitz`), font spans, page dimensions, and embedded XObjects/images. Pages below a minimum native character threshold (`< 40` chars) with rendered graphics trigger **OCR** (`pytesseract` or `paddleocr`).
   - **DOCX**: Extracts paragraphs, style names, runs/fonts, core XML properties, and embedded `word/media/*` images.
   - **TXT**: Normalizes encoding and splits structural paragraphs.
   - **Standalone Images**: Passed directly to image extraction + optional OCR text extraction if text is present in the scan.

3. **Parallel Forensic & ML Analysis**:
   - **Metadata & Structure (`forensics_service.py`)**: Separates `observable_metadata` (timestamps, producer/creator, font inventory, image color space/dimensions, structural anomalies) from `inferred_observations`.
   - **Text Analysis (`text_detector_service.py`)**:
     - Computes real stylometric & statistical features per paragraph (word count, sentence length mean/variance/burstiness, type-token ratio, punctuation entropy, optional GPT-2 perplexity).
     - Runs calibrated ensemble inference ONLY if trained model artifacts exist in `models/text_detector/`. Otherwise marks `model_status = "unavailable"` and `ai_probability = null`.
     - Aggregates paragraph classifications into a **Mixed-Content Profile** (proportion of AI-associated, human-associated, mixed/uncertain paragraphs, variance, transition score) rather than a naive mean.
   - **Image Analysis (`image_detector_service.py`)**:
     - Computes observable signal forensics (EXIF, ELA mean/std, FFT radial high-frequency ratio, Laplacian variance, channel correlation).
     - Runs trained EfficientNet/ViT/CNN inference ONLY if trained weights exist in `models/image_detector/`. Otherwise marks `model_status = "unavailable"`.

4. **RAG & Grounded Explanation (`rag_service.py`, `llm_explanation_service.py`)**:
   - Indexes curated research/methodology markdown documents + user institutional AI policies using `SentenceTransformer` embeddings + `FAISS` (with automatic TF-IDF fallback if embeddings/FAISS cannot load offline).
   - Retrieves top-k relevant passages for the document's observed signals (e.g. mixed-content transitions, short-paragraph uncertainty, image recompression limits, metadata caveats).
   - Generates structured explanations via `google-genai` (or OpenAI/Ollama), constrained to cite ONLY retrieved chunk IDs and observed document evidence, explicitly covering:
     - Why sections were flagged (or why model scoring is unavailable)
     - Influencing features
     - Supporting evidence
     - What the model cannot determine
     - Why results are not proof of authorship

## 3. Security & Privacy Controls

- **Authentication**: Password hashing via Argon2/bcrypt (`passlib`), short-lived HS256 JWT access tokens.
- **Authorization**: Every document, analysis run, PDF export, and institutional policy query enforces `owner_id == current_user.id`.
- **Safe File Handling**: Randomized UUID storage keys outside web roots; automatic retention purge background sweep; no raw document text logged in application logs.
