from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.models import AnalysisRun, AuditLog, Document, User
from app.db.session import get_db
from app.schemas.analysis import (
    DetailedReportOut,
    DocumentStatusOut,
    DocumentSummaryOut,
    ImageResultOut,
    ParagraphResultOut,
)
from app.services.file_validator import FileValidationError, validate_upload
from app.services.pipeline_orchestrator import purge_expired_documents, run_document_analysis

router = APIRouter(prefix="/documents", tags=["documents"])


def _to_summary(doc: Document) -> DocumentSummaryOut:
    run = doc.analysis_run
    return DocumentSummaryOut(
        id=doc.id,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        mime_type=doc.mime_type,
        file_size_bytes=doc.file_size_bytes,
        page_count=doc.page_count,
        has_images=doc.has_images,
        is_scanned=doc.is_scanned,
        status=doc.status,
        current_stage=doc.current_stage,
        progress_percent=doc.progress_percent,
        error_message=doc.error_message,
        created_at=doc.created_at,
        completed_at=doc.completed_at,
        text_overall_label=run.text_overall_label if run else None,
        text_model_status=run.text_model_status if run else None,
        image_model_status=run.image_model_status if run else None,
    )


@router.post("/upload", response_model=DocumentSummaryOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    sync: bool = Query(default=False, description="Run analysis synchronously if true"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw_bytes = await file.read()
    try:
        validated = validate_upload(file.filename or "upload", raw_bytes)
    except FileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    settings.ensure_directories()
    user_dir = settings.UPLOAD_DIR / current_user.id
    user_dir.mkdir(parents=True, exist_ok=True)
    storage_name = f"{uuid.uuid4()}_{validated.sanitized_filename}"
    stored_path = user_dir / storage_name
    stored_path.write_bytes(validated.raw_bytes)

    doc = Document(
        owner_id=current_user.id,
        original_filename=validated.sanitized_filename,
        stored_path=str(stored_path),
        file_type=validated.file_type,
        mime_type=validated.mime_type,
        file_size_bytes=validated.size_bytes,
        sha256_hash=validated.sha256_hash,
        status="queued",
        current_stage="queued",
        progress_percent=5,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=current_user.retention_hours),
    )
    db.add(doc)
    db.flush()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="document_uploaded",
            resource_id=doc.id,
            details={"file_type": doc.file_type, "size_bytes": doc.file_size_bytes},
        )
    )
    db.commit()
    db.refresh(doc)

    if sync:
        run_document_analysis(doc.id)
        db.refresh(doc)
    else:
        background_tasks.add_task(run_document_analysis, doc.id)

    return _to_summary(doc)


@router.get("", response_model=List[DocumentSummaryOut])
def list_documents(
    file_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    purge_expired_documents(db)
    query = db.query(Document).filter(Document.owner_id == current_user.id)
    if file_type:
        query = query.filter(Document.file_type == file_type)
    if status_filter:
        query = query.filter(Document.status == status_filter)
    if q:
        query = query.filter(Document.original_filename.ilike(f"%{q.strip()}%"))
    docs = query.order_by(Document.created_at.desc()).limit(100).all()
    return [_to_summary(d) for d in docs]


@router.get("/{document_id}/status", response_model=DocumentStatusOut)
def get_document_status(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return DocumentStatusOut(
        id=doc.id,
        status=doc.status,
        current_stage=doc.current_stage,
        progress_percent=doc.progress_percent,
        error_message=doc.error_message,
    )


@router.get("/{document_id}/report", response_model=DetailedReportOut)
def get_document_report(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if doc.status != "completed" or not doc.analysis_run:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Analysis report is not ready yet (current status: {doc.status}).",
        )
    run: AnalysisRun = doc.analysis_run
    return DetailedReportOut(
        document=_to_summary(doc),
        extracted_text=run.extracted_text,
        ocr_used=run.ocr_used,
        ocr_engine=run.ocr_engine,
        text_model_status=run.text_model_status,
        text_model_name=run.text_model_name,
        text_overall_label=run.text_overall_label,
        text_calibrated_ai_prob=run.text_calibrated_ai_prob,
        text_uncertainty_band=run.text_uncertainty_band,
        text_summary=run.text_summary_json,
        image_model_status=run.image_model_status,
        image_model_name=run.image_model_name,
        image_summary=run.image_summary_json,
        forensics=run.forensics_json,
        rag_explanation=run.rag_explanation_json,
        limitations=run.limitations_json,
        paragraphs=[ParagraphResultOut.model_validate(p) for p in run.paragraphs],
        images=[ImageResultOut.model_validate(i) for i in run.images],
        pdf_available=bool(run.pdf_report_path and Path(run.pdf_report_path).exists()),
    )


@router.get("/{document_id}/report.pdf")
def download_pdf_report(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc or not doc.analysis_run or not doc.analysis_run.pdf_report_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF report not available.")
    pdf_path = Path(doc.analysis_run.pdf_report_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF report file missing.")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"docudetect_report_{doc.original_filename}.pdf",
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if doc.stored_path:
        Path(doc.stored_path).unlink(missing_ok=True)
    if doc.analysis_run and doc.analysis_run.pdf_report_path:
        Path(doc.analysis_run.pdf_report_path).unlink(missing_ok=True)
    db.delete(doc)
    db.add(AuditLog(user_id=current_user.id, action="document_deleted", resource_id=document_id))
    db.commit()
