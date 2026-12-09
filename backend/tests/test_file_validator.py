import io
import zipfile
import pytest
from PIL import Image

from app.services.file_validator import FileValidationError, validate_upload


def test_rejects_spoofed_pdf_magic():
    with pytest.raises(FileValidationError):
        validate_upload("fake.pdf", b"This is not really a PDF file")


def test_rejects_unsupported_extension():
    with pytest.raises(FileValidationError):
        validate_upload("script.exe", b"MZ\x90\x00")


def test_rejects_null_bytes_in_txt():
    with pytest.raises(FileValidationError):
        validate_upload("payload.txt", b"hello\x00world")


def test_accepts_valid_png():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(120, 150, 200)).save(buf, format="PNG")
    res = validate_upload("sample.png", buf.getvalue())
    assert res.file_type == "image"
    assert res.mime_type == "image/png"


def test_rejects_zip_slip_in_docx():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("../../evil.xml", "<bad/>")
    with pytest.raises(FileValidationError):
        validate_upload("malicious.docx", buf.getvalue())
