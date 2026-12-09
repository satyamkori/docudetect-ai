from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class ParagraphResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    paragraph_index: int
    page_number: Optional[int] = None
    text_excerpt: str
    word_count: int
    sentence_count: int
    classification: str
    ai_probability: Optional[float] = None
    confidence_interval: Optional[Dict[str, float]] = None
    stylometrics_json: Dict[str, Any]
    feature_contributions: List[Dict[str, Any]]
    explanation: str


class ImageResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    image_index: int
    source_location: str
    image_format: str
    width: int
    height: int
    model_status: str
    classification: str
    synthetic_probability: Optional[float] = None
    observable_signals_json: Dict[str, Any]
    limitations_notes: List[str]


class DocumentSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    file_type: str
    mime_type: str
    file_size_bytes: int
    page_count: int
    has_images: bool
    is_scanned: bool
    status: str
    current_stage: str
    progress_percent: int
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    text_overall_label: Optional[str] = None
    text_model_status: Optional[str] = None
    image_model_status: Optional[str] = None


class DocumentStatusOut(BaseModel):
    id: str
    status: str
    current_stage: str
    progress_percent: int
    error_message: Optional[str] = None


class DetailedReportOut(BaseModel):
    document: DocumentSummaryOut
    extracted_text: str
    ocr_used: bool
    ocr_engine: Optional[str] = None
    text_model_status: str
    text_model_name: Optional[str] = None
    text_overall_label: str
    text_calibrated_ai_prob: Optional[float] = None
    text_uncertainty_band: Optional[Dict[str, float]] = None
    text_summary: Dict[str, Any]
    image_model_status: str
    image_model_name: Optional[str] = None
    image_summary: Dict[str, Any]
    forensics: Dict[str, Any]
    rag_explanation: Dict[str, Any]
    limitations: List[str]
    paragraphs: List[ParagraphResultOut]
    images: List[ImageResultOut]
    pdf_available: bool


class DashboardStatsOut(BaseModel):
    total_documents: int
    completed_documents: int
    text_breakdown: Dict[str, int]
    image_breakdown: Dict[str, int]
    recent_documents: List[DocumentSummaryOut]
    trends: List[Dict[str, Any]]
    models_status: Dict[str, Any]
