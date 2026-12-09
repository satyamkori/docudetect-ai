import io
import fitz
from docx import Document as DocxDocument
from PIL import Image

from app.services.document_processor import document_processor


def test_process_pdf_with_text_and_image():
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "First paragraph of technical forensic prose with multiple sentences. It verifies PyMuPDF extraction.\n\nSecond paragraph discussing empirical evidence and human review.")

    img_buf = io.BytesIO()
    Image.new("RGB", (48, 48), color=(40, 80, 120)).save(img_buf, format="PNG")
    page.insert_image(fitz.Rect(72, 200, 140, 268), stream=img_buf.getvalue())

    out = document_processor.process(pdf.tobytes(), "pdf")
    assert out.file_type == "pdf"
    assert out.page_count == 1
    assert len(out.paragraphs) >= 1
    assert len(out.images) == 1


def test_process_docx():
    doc = DocxDocument()
    doc.add_paragraph("Paragraph one has sufficient length for segmentation and stylometric feature extraction.")
    doc.add_paragraph("Paragraph two demonstrates mixed-content analysis structure across independent sections.")
    buf = io.BytesIO()
    doc.save(buf)

    out = document_processor.process(buf.getvalue(), "docx")
    assert out.file_type == "docx"
    assert len(out.paragraphs) == 2
