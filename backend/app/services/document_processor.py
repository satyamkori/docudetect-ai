from dataclasses import dataclass, field
import io
import re
from typing import Any, Dict, List, Optional
import fitz  # PyMuPDF
from docx import Document as DocxDocument
from PIL import Image

from app.services.ocr_service import ocr_service

MIN_NATIVE_CHARS_PER_PAGE = 40
MAX_EXTRACTED_IMAGES = 24


@dataclass
class ExtractedParagraph:
    index: int
    text: str
    page_number: Optional[int] = None


@dataclass
class ExtractedImage:
    index: int
    source_location: str
    image_format: str
    width: int
    height: int
    image_bytes: bytes


@dataclass
class ExtractedDocument:
    file_type: str
    page_count: int
    full_text: str
    paragraphs: List[ExtractedParagraph] = field(default_factory=list)
    images: List[ExtractedImage] = field(default_factory=list)
    is_scanned: bool = False
    ocr_used: bool = False
    ocr_engine: Optional[str] = None
    ocr_warnings: List[str] = field(default_factory=list)
    raw_structure_info: Dict[str, Any] = field(default_factory=dict)


def split_into_paragraphs(text: str, page_number: Optional[int] = None, start_index: int = 0) -> List[ExtractedParagraph]:
    """Split text into meaningful paragraphs while preserving order."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    raw_blocks = re.split(r"\n\s*\n+", normalized)
    paragraphs: List[ExtractedParagraph] = []
    idx = start_index
    for block in raw_blocks:
        cleaned = re.sub(r"[ \t]+", " ", block).strip()
        if len(cleaned) >= 15:
            paragraphs.append(ExtractedParagraph(index=idx, text=cleaned, page_number=page_number))
            idx += 1
    # Fallback: if no double-newline blocks, split by single lines when long enough
    if not paragraphs and normalized.strip():
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in normalized.split("\n") if len(ln.strip()) >= 15]
        for ln in lines:
            paragraphs.append(ExtractedParagraph(index=idx, text=ln, page_number=page_number))
            idx += 1
    if not paragraphs and normalized.strip():
        paragraphs.append(ExtractedParagraph(index=idx, text=normalized.strip(), page_number=page_number))
    return paragraphs


class DocumentProcessor:
    """Routes PDF, DOCX, TXT, and Image files through the appropriate extraction & OCR pipeline."""

    def process(self, raw_bytes: bytes, file_type: str) -> ExtractedDocument:
        if file_type == "pdf":
            return self._process_pdf(raw_bytes)
        if file_type == "docx":
            return self._process_docx(raw_bytes)
        if file_type == "txt":
            return self._process_txt(raw_bytes)
        if file_type == "image":
            return self._process_image(raw_bytes)
        raise ValueError(f"Unsupported file_type: {file_type}")

    def _process_pdf(self, raw_bytes: bytes) -> ExtractedDocument:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        paragraphs: List[ExtractedParagraph] = []
        images: List[ExtractedImage] = []
        seen_xrefs = set()
        page_texts: List[str] = []
        scanned_pages = 0
        ocr_used = False
        ocr_engine: Optional[str] = None
        ocr_warnings: List[str] = []

        para_idx = 0
        img_idx = 0

        for page_num in range(len(doc)):
            page = doc[page_num]
            native_text = page.get_text("text").strip()
            page_images = page.get_images(full=True)

            # Extract unique embedded images up to limit
            for img_info in page_images:
                if img_idx >= MAX_EXTRACTED_IMAGES:
                    break
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    extracted = doc.extract_image(xref)
                    img_bytes = extracted.get("image")
                    if not img_bytes:
                        continue
                    with Image.open(io.BytesIO(img_bytes)) as pil_img:
                        w, h = pil_img.size
                        fmt = (pil_img.format or extracted.get("ext", "png")).upper()
                    # Ignore tiny 1-5px decorative spacers
                    if w < 16 or h < 16:
                        continue
                    images.append(
                        ExtractedImage(
                            index=img_idx,
                            source_location=f"pdf_page_{page_num + 1}_xref_{xref}",
                            image_format=fmt,
                            width=w,
                            height=h,
                            image_bytes=img_bytes,
                        )
                    )
                    img_idx += 1
                except Exception:
                    continue

            # Detect scanned page (sparse native text but contains images/drawings)
            if len(native_text) < MIN_NATIVE_CHARS_PER_PAGE and (len(page_images) > 0 or len(page.get_drawings()) > 0):
                scanned_pages += 1
                pix = page.get_pixmap(dpi=200)
                ocr_res = ocr_service.extract_text_from_image_bytes(pix.tobytes("png"))
                if ocr_res.available and ocr_res.text:
                    ocr_used = True
                    ocr_engine = ocr_res.engine
                    native_text = ocr_res.text
                elif ocr_res.warning and ocr_res.warning not in ocr_warnings:
                    ocr_warnings.append(ocr_res.warning)

            if native_text:
                page_texts.append(native_text)
                page_paras = split_into_paragraphs(native_text, page_number=page_num + 1, start_index=para_idx)
                paragraphs.extend(page_paras)
                para_idx += len(page_paras)

        is_scanned = len(doc) > 0 and (scanned_pages / len(doc)) >= 0.5
        return ExtractedDocument(
            file_type="pdf",
            page_count=len(doc),
            full_text="\n\n".join(page_texts),
            paragraphs=paragraphs,
            images=images,
            is_scanned=is_scanned,
            ocr_used=ocr_used,
            ocr_engine=ocr_engine,
            ocr_warnings=ocr_warnings,
            raw_structure_info={"scanned_pages": scanned_pages, "total_pages": len(doc)},
        )

    def _process_docx(self, raw_bytes: bytes) -> ExtractedDocument:
        docx_obj = DocxDocument(io.BytesIO(raw_bytes))
        paragraphs: List[ExtractedParagraph] = []
        full_blocks: List[str] = []
        idx = 0
        for p in docx_obj.paragraphs:
            text = re.sub(r"\s+", " ", p.text).strip()
            if len(text) >= 15:
                paragraphs.append(ExtractedParagraph(index=idx, text=text, page_number=None))
                full_blocks.append(text)
                idx += 1
        # Also collect text from tables if present
        for table in docx_obj.tables:
            row_texts = []
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    row_texts.append(" | ".join(cells))
            if row_texts:
                joined = "\n".join(row_texts)
                full_blocks.append(joined)

        images: List[ExtractedImage] = []
        img_idx = 0
        for rel in docx_obj.part.rels.values():
            if img_idx >= MAX_EXTRACTED_IMAGES:
                break
            if "image" in rel.reltype:
                try:
                    blob = rel.target_part.blob
                    with Image.open(io.BytesIO(blob)) as pil_img:
                        w, h = pil_img.size
                        fmt = (pil_img.format or "PNG").upper()
                    if w >= 16 and h >= 16:
                        images.append(
                            ExtractedImage(
                                index=img_idx,
                                source_location=f"docx_media_{rel.rId}",
                                image_format=fmt,
                                width=w,
                                height=h,
                                image_bytes=blob,
                            )
                        )
                        img_idx += 1
                except Exception:
                    continue

        approx_pages = max(1, (sum(len(p.text.split()) for p in paragraphs) // 350) + 1)
        return ExtractedDocument(
            file_type="docx",
            page_count=approx_pages,
            full_text="\n\n".join(full_blocks),
            paragraphs=paragraphs,
            images=images,
            is_scanned=False,
            ocr_used=False,
        )

    def _process_txt(self, raw_bytes: bytes) -> ExtractedDocument:
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1", errors="replace")
        paragraphs = split_into_paragraphs(text, page_number=1, start_index=0)
        approx_pages = max(1, (len(text.split()) // 400) + 1)
        return ExtractedDocument(
            file_type="txt",
            page_count=approx_pages,
            full_text=text.strip(),
            paragraphs=paragraphs,
            images=[],
        )

    def _process_image(self, raw_bytes: bytes) -> ExtractedDocument:
        with Image.open(io.BytesIO(raw_bytes)) as pil_img:
            w, h = pil_img.size
            fmt = (pil_img.format or "PNG").upper()

        ocr_res = ocr_service.extract_text_from_image_bytes(raw_bytes)
        paragraphs = split_into_paragraphs(ocr_res.text, page_number=1) if ocr_res.text else []
        warnings = [ocr_res.warning] if ocr_res.warning else []

        return ExtractedDocument(
            file_type="image",
            page_count=1,
            full_text=ocr_res.text,
            paragraphs=paragraphs,
            images=[
                ExtractedImage(
                    index=0,
                    source_location="standalone_image_upload",
                    image_format=fmt,
                    width=w,
                    height=h,
                    image_bytes=raw_bytes,
                )
            ],
            is_scanned=True,
            ocr_used=ocr_res.available and bool(ocr_res.text),
            ocr_engine=ocr_res.engine if ocr_res.available else None,
            ocr_warnings=warnings,
        )


document_processor = DocumentProcessor()
