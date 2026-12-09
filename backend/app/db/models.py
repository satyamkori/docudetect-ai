from datetime import datetime, timezone
import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(120), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), default="analyst", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    retention_hours = Column(Integer, default=72, nullable=False)
    preferred_theme = Column(String(16), default="light", nullable=False)
    auto_delete_raw_files = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    documents = relationship("Document", back_populates="owner", cascade="all, delete-orphan")
    policies = relationship("InstitutionalPolicy", back_populates="owner", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=new_uuid)
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), nullable=True)
    file_type = Column(String(32), nullable=False)  # pdf | docx | txt | image
    mime_type = Column(String(128), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    page_count = Column(Integer, default=1, nullable=False)
    has_images = Column(Boolean, default=False, nullable=False)
    is_scanned = Column(Boolean, default=False, nullable=False)
    status = Column(String(32), default="queued", nullable=False)  # queued | processing | completed | failed
    current_stage = Column(String(64), default="queued", nullable=False)
    progress_percent = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    owner = relationship("User", back_populates="documents")
    analysis_run = relationship("AnalysisRun", back_populates="document", uselist=False, cascade="all, delete-orphan")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), unique=True, nullable=False)
    extracted_text = Column(Text, default="", nullable=False)
    ocr_used = Column(Boolean, default=False, nullable=False)
    ocr_engine = Column(String(64), nullable=True)

    # Text Detection Summary
    text_model_status = Column(String(48), nullable=False)  # calibrated_model_ready | unavailable
    text_model_name = Column(String(128), nullable=True)
    text_overall_label = Column(String(64), nullable=False)  # human_associated | mixed_or_uncertain | ai_associated | unscored_model_unavailable
    text_calibrated_ai_prob = Column(Float, nullable=True)
    text_uncertainty_band = Column(JSON, nullable=True)  # {"lower": float, "upper": float, "std": float}
    text_summary_json = Column(JSON, default=dict, nullable=False)

    # Image Detection Summary
    image_model_status = Column(String(48), nullable=False)  # calibrated_model_ready | unavailable | no_images
    image_model_name = Column(String(128), nullable=True)
    image_summary_json = Column(JSON, default=dict, nullable=False)

    # Document Forensics (strictly separating observable vs inferred)
    forensics_json = Column(JSON, default=dict, nullable=False)

    # RAG & LLM Explanation
    rag_explanation_json = Column(JSON, default=dict, nullable=False)
    limitations_json = Column(JSON, default=list, nullable=False)
    pdf_report_path = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    document = relationship("Document", back_populates="analysis_run")
    paragraphs = relationship("ParagraphResult", back_populates="analysis_run", cascade="all, delete-orphan", order_by="ParagraphResult.paragraph_index")
    images = relationship("ImageResult", back_populates="analysis_run", cascade="all, delete-orphan", order_by="ImageResult.image_index")


class ParagraphResult(Base):
    __tablename__ = "paragraph_results"

    id = Column(String(36), primary_key=True, default=new_uuid)
    analysis_run_id = Column(String(36), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    paragraph_index = Column(Integer, nullable=False)
    page_number = Column(Integer, nullable=True)
    text_excerpt = Column(Text, nullable=False)
    word_count = Column(Integer, nullable=False)
    sentence_count = Column(Integer, nullable=False)
    classification = Column(String(48), nullable=False)  # human_associated | mixed_or_uncertain | ai_associated | unscored_model_unavailable
    ai_probability = Column(Float, nullable=True)
    confidence_interval = Column(JSON, nullable=True)
    stylometrics_json = Column(JSON, default=dict, nullable=False)
    feature_contributions = Column(JSON, default=list, nullable=False)
    explanation = Column(Text, nullable=False)

    analysis_run = relationship("AnalysisRun", back_populates="paragraphs")


class ImageResult(Base):
    __tablename__ = "image_results"

    id = Column(String(36), primary_key=True, default=new_uuid)
    analysis_run_id = Column(String(36), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    image_index = Column(Integer, nullable=False)
    source_location = Column(String(128), nullable=False)  # e.g., "page_2_xref_14" or "standalone_upload"
    image_format = Column(String(32), nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    model_status = Column(String(48), nullable=False)
    classification = Column(String(48), nullable=False)  # real_associated | synthetic_associated | uncertain | unscored_model_unavailable
    synthetic_probability = Column(Float, nullable=True)
    observable_signals_json = Column(JSON, default=dict, nullable=False)
    limitations_notes = Column(JSON, default=list, nullable=False)
    preview_path = Column(String(512), nullable=True)

    analysis_run = relationship("AnalysisRun", back_populates="images")


class InstitutionalPolicy(Base):
    __tablename__ = "institutional_policies"

    id = Column(String(36), primary_key=True, default=new_uuid)
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    organization = Column(String(160), default="Default Organization", nullable=False)
    content = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    owner = relationship("User", back_populates="policies")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), nullable=True, index=True)
    action = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=True)
    details = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
