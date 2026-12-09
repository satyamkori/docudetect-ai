export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  retention_hours: number;
  preferred_theme: "light" | "dark";
  auto_delete_raw_files: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface DocumentSummary {
  id: string;
  original_filename: string;
  file_type: "pdf" | "docx" | "txt" | "image";
  mime_type: string;
  file_size_bytes: number;
  page_count: number;
  has_images: boolean;
  is_scanned: boolean;
  status: "queued" | "processing" | "completed" | "failed";
  current_stage: string;
  progress_percent: number;
  error_message?: string | null;
  created_at: string;
  completed_at?: string | null;
  text_overall_label?: string | null;
  text_model_status?: string | null;
  image_model_status?: string | null;
}

export interface DocumentStatus {
  id: string;
  status: "queued" | "processing" | "completed" | "failed";
  current_stage: string;
  progress_percent: number;
  error_message?: string | null;
}

export interface ParagraphResult {
  id: string;
  paragraph_index: number;
  page_number?: number | null;
  text_excerpt: string;
  word_count: number;
  sentence_count: number;
  classification:
    | "human_associated"
    | "mixed_or_uncertain"
    | "ai_associated"
    | "unscored_model_unavailable";
  ai_probability?: number | null;
  confidence_interval?: { lower: number; upper: number; half_width: number } | null;
  stylometrics_json: Record<string, number>;
  feature_contributions: Array<{ feature: string; value: number; interpretation: string }>;
  explanation: string;
}

export interface ImageResult {
  id: string;
  image_index: number;
  source_location: string;
  image_format: string;
  width: number;
  height: number;
  model_status: string;
  classification:
    | "real_associated"
    | "uncertain"
    | "synthetic_associated"
    | "unscored_model_unavailable";
  synthetic_probability?: number | null;
  observable_signals_json: Record<string, number>;
  limitations_notes: string[];
}

export interface ForensicsReport {
  observable_metadata: Record<string, unknown>;
  inferred_observations: Array<{
    category: string;
    severity: string;
    observation: string;
    caveat: string;
  }>;
  epistemic_note: string;
}

export interface RagChunk {
  chunk_id: string;
  source_id: string;
  source_title: string;
  source_type: string;
  score: number;
  content: string;
}

export interface RagExplanation {
  llm_status: string;
  llm_provider: string;
  retrieval_backend?: string;
  summary: string;
  why_flagged: string;
  influencing_features: string[];
  supporting_evidence: string[];
  what_model_cannot_determine: string[];
  why_not_proof: string;
  cited_chunk_ids: string[];
  retrieved_sources: RagChunk[];
}

export interface DetailedReport {
  document: DocumentSummary;
  extracted_text: string;
  ocr_used: boolean;
  ocr_engine?: string | null;
  text_model_status: string;
  text_model_name?: string | null;
  text_overall_label: string;
  text_calibrated_ai_prob?: number | null;
  text_uncertainty_band?: { lower: number; upper: number; cross_paragraph_std?: number } | null;
  text_summary: {
    total_paragraphs: number;
    total_words: number;
    paragraph_counts: Record<string, number>;
    word_weighted_proportions: Record<string, number>;
    mixed_content_detected: boolean;
    cross_paragraph_std?: number;
    note?: string;
  };
  image_model_status: string;
  image_model_name?: string | null;
  image_summary: {
    total_images: number;
    counts: Record<string, number>;
    note?: string;
  };
  forensics: ForensicsReport;
  rag_explanation: RagExplanation;
  limitations: string[];
  paragraphs: ParagraphResult[];
  images: ImageResult[];
  pdf_available: boolean;
}

export interface DashboardStats {
  total_documents: number;
  completed_documents: number;
  text_breakdown: Record<string, number>;
  image_breakdown: Record<string, number>;
  recent_documents: DocumentSummary[];
  trends: Array<{
    date: string;
    documents: number;
    ai_associated: number;
    mixed_or_uncertain: number;
    human_associated: number;
    unscored: number;
  }>;
  models_status: {
    text_detector: { available: boolean; status: string; model_name?: string | null; evaluation_metrics?: unknown };
    image_detector: { available: boolean; status: string; model_name?: string | null; evaluation_metrics?: unknown };
    ocr: { tesseract_available: boolean; paddleocr_available: boolean; configured_engine: string };
    rag_llm: { provider: string; configured: boolean; fallback_mode: string };
  };
}

export interface InstitutionalPolicy {
  id: string;
  title: string;
  organization: string;
  content: string;
  is_active: boolean;
  created_at: string;
}
