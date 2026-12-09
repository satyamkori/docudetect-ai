from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging_config import logger
from app.db.models import (
    AnalysisRun,
    AuditLog,
    Document,
    ImageResult,
    InstitutionalPolicy,
    ParagraphResult,
    User,
)
from app.db.session import SessionLocal
from app.services.document_processor import document_processor
from app.services.forensics_service import forensics_service
from app.services.image_detector_service import image_detector_service
from app.services.llm_explanation_service import llm_explanation_service
from app.services.rag_service import rag_service
from app.services.report_service import report_service
from app.services.text_detector_service import text_detector_service

BASE_LIMITATIONS = [
    "AI-content detection scores reflect probabilistic patterns and never constitute definitive proof of authorship.",
    "Short passages (<45 words), heavily edited prose, non-native English writing, and boilerplate templates increase error rates.",
    "Unseen text or image generators outside training data coverage may reduce sensitivity or shift calibration.",
    "Container metadata (PDF/DOCX/EXIF) records software history and can be stripped or altered; it cannot establish authorship.",
]


def _update_stage(db: Session, doc: Document, stage: str, pct: int) -> None:
    doc.current_stage = stage
    doc.progress_percent = pct
    db.commit()


def purge_expired_documents(db: Session) -> int:
    """Privacy-aware retention sweep deleting expired raw upload files and records."""
    now = datetime.now(timezone.utc)
    expired = db.query(Document).filter(Document.expires_at.isnot(None), Document.expires_at < now).all()
    count = 0
    for doc in expired:
        if doc.stored_path:
            Path(doc.stored_path).unlink(missing_ok=True)
        if doc.analysis_run and doc.analysis_run.pdf_report_path:
            Path(doc.analysis_run.pdf_report_path).unlink(missing_ok=True)
        db.delete(doc)
        count += 1
    if count:
        db.commit()
        logger.info("Purged %d expired document(s) per retention policy.", count)
    return count


def run_document_analysis(document_id: str) -> None:
    """Executes the full modular forensic pipeline for a queued Document."""
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return
        user = db.query(User).filter(User.id == doc.owner_id).first()
        doc.status = "processing"
        _update_stage(db, doc, "extracting_text_and_images", 15)

        raw_bytes = Path(doc.stored_path).read_bytes()
        extracted = document_processor.process(raw_bytes, doc.file_type)
        doc.page_count = extracted.page_count
        doc.has_images = len(extracted.images) > 0
        doc.is_scanned = extracted.is_scanned
        db.commit()

        _update_stage(db, doc, "analyzing_metadata_forensics", 35)
        forensics = forensics_service.analyze(raw_bytes, doc.file_type)

        _update_stage(db, doc, "running_text_detection", 55)
        text_res = text_detector_service.analyze_paragraphs(extracted.paragraphs)

        _update_stage(db, doc, "running_image_detection", 70)
        image_res = image_detector_service.analyze_images(extracted.images)

        _update_stage(db, doc, "retrieving_rag_evidence", 85)
        policies = []
        if user:
            policy_rows = (
                db.query(InstitutionalPolicy)
                .filter(InstitutionalPolicy.owner_id == user.id, InstitutionalPolicy.is_active.is_(True))
                .all()
            )
            policies = [
                {"id": p.id, "title": p.title, "organization": p.organization, "content": p.content}
                for p in policy_rows
            ]

        rag_query = (
            f"AI text detection {text_res.get('overall_label')} mixed content calibration "
            f"limitations image forensics {image_res.get('model_status')} metadata analysis"
        )
        retrieved_bundle = rag_service.retrieve(rag_query, top_k=4, policies=policies)
        rag_explanation = llm_explanation_service.generate_explanation(
            text_res, image_res, forensics, retrieved_bundle
        )

        limitations = list(BASE_LIMITATIONS)
        if extracted.ocr_warnings:
            limitations.extend(extracted.ocr_warnings)
        if text_res["model_status"] == "unavailable":
            limitations.append(
                "Text ML detector weights are not loaded in models/text_detector/; only observable stylometrics are reported."
            )
        if image_res["model_status"] == "unavailable":
            limitations.append(
                "Image ML classifier weights are not loaded in models/image_detector/; only observable CV signal forensics are reported."
            )

        _update_stage(db, doc, "generating_pdf_report", 95)
        report_path = settings.REPORT_DIR / f"{doc.id}_report.pdf"
        report_service.generate_pdf(
            report_path,
            {
                "original_filename": doc.original_filename,
                "file_type": doc.file_type,
                "page_count": doc.page_count,
                "sha256_hash": doc.sha256_hash,
            },
            text_res,
            image_res,
            forensics,
            rag_explanation,
            limitations,
        )

        # Save AnalysisRun and child records
        run = AnalysisRun(
            document_id=doc.id,
            extracted_text=extracted.full_text,
            ocr_used=extracted.ocr_used,
            ocr_engine=extracted.ocr_engine,
            text_model_status=text_res["model_status"],
            text_model_name=text_res["model_name"],
            text_overall_label=text_res["overall_label"],
            text_calibrated_ai_prob=text_res["calibrated_ai_prob"],
            text_uncertainty_band=text_res["uncertainty_band"],
            text_summary_json=text_res["summary"],
            image_model_status=image_res["model_status"],
            image_model_name=image_res["model_name"],
            image_summary_json=image_res["summary"],
            forensics_json=forensics,
            rag_explanation_json=rag_explanation,
            limitations_json=limitations,
            pdf_report_path=str(report_path),
        )
        db.add(run)
        db.flush()

        for p in text_res["paragraphs"]:
            db.add(
                ParagraphResult(
                    analysis_run_id=run.id,
                    paragraph_index=p["paragraph_index"],
                    page_number=p["page_number"],
                    text_excerpt=p["text_excerpt"],
                    word_count=p["word_count"],
                    sentence_count=p["sentence_count"],
                    classification=p["classification"],
                    ai_probability=p["ai_probability"],
                    confidence_interval=p["confidence_interval"],
                    stylometrics_json=p["stylometrics_json"],
                    feature_contributions=p["feature_contributions"],
                    explanation=p["explanation"],
                )
            )

        for img in image_res["images"]:
            db.add(
                ImageResult(
                    analysis_run_id=run.id,
                    image_index=img["image_index"],
                    source_location=img["source_location"],
                    image_format=img["image_format"],
                    width=img["width"],
                    height=img["height"],
                    model_status=img["model_status"],
                    classification=img["classification"],
                    synthetic_probability=img["synthetic_probability"],
                    observable_signals_json=img["observable_signals_json"],
                    limitations_notes=img["limitations_notes"],
                )
            )

        if user and user.auto_delete_raw_files and doc.stored_path:
            Path(doc.stored_path).unlink(missing_ok=True)
            doc.stored_path = None

        doc.status = "completed"
        doc.current_stage = "completed"
        doc.progress_percent = 100
        doc.completed_at = datetime.now(timezone.utc)
        if user:
            doc.expires_at = datetime.now(timezone.utc) + timedelta(hours=user.retention_hours)

        db.add(
            AuditLog(
                user_id=doc.owner_id,
                action="document_analyzed",
                resource_id=doc.id,
                details={
                    "file_type": doc.file_type,
                    "text_model_status": text_res["model_status"],
                    "image_model_status": image_res["model_status"],
                },
            )
        )
        db.commit()
    except Exception as exc:
        logger.exception("Analysis pipeline failed for document %s", document_id)
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.status = "failed"
            doc.current_stage = "failed"
            doc.error_message = str(exc)[:500]
            db.commit()
    finally:
        db.close()
