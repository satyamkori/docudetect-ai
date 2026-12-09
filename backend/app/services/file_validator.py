from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import zipfile
from PIL import Image

from app.core.config import settings
from app.core.security import sanitize_filename

# Guard against decompression / pixel bombs
Image.MAX_IMAGE_PIXELS = 40_000_000  # 40 megapixels max
MAX_DOCX_UNCOMPRESSED_BYTES = 80 * 1024 * 1024  # 80 MB
MAX_DOCX_ENTRIES = 1000

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".jpg", ".jpeg", ".png"}


@dataclass
class ValidatedUpload:
    sanitized_filename: str
    file_type: str  # pdf | docx | txt | image
    mime_type: str
    size_bytes: int
    sha256_hash: str
    raw_bytes: bytes


class FileValidationError(ValueError):
    """Raised when an uploaded file fails security or format validation."""


def _detect_magic_type(data: bytes, ext: str) -> tuple[str, str]:
    if ext == ".pdf":
        # Some PDFs have minor leading whitespace before %PDF-
        if b"%PDF-" not in data[:1024]:
            raise FileValidationError("File extension is .pdf, but valid PDF magic header (%PDF-) was not found.")
        return "pdf", "application/pdf"

    if ext == ".png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise FileValidationError("File extension is .png, but PNG magic bytes are invalid.")
        _validate_image_bytes(data, "PNG")
        return "image", "image/png"

    if ext in {".jpg", ".jpeg"}:
        if not data.startswith(b"\xff\xd8\xff"):
            raise FileValidationError("File extension is JPEG, but JPEG magic bytes are invalid.")
        _validate_image_bytes(data, "JPEG")
        return "image", "image/jpeg"

    if ext == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise FileValidationError("File extension is .docx, but ZIP/OOXML magic header is invalid.")
        _validate_docx_archive(data)
        return "docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    if ext == ".txt":
        # Reject binary null bytes or executables masquerading as .txt
        if b"\x00" in data[:8192]:
            raise FileValidationError("Uploaded .txt file contains binary null bytes and was rejected.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            try:
                data.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise FileValidationError("Uploaded .txt file is not valid readable text.") from exc
        return "txt", "text/plain"

    raise FileValidationError(f"Unsupported file extension: {ext}")


def _validate_image_bytes(data: bytes, expected_format: str) -> None:
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            if img.format != expected_format:
                raise FileValidationError(
                    f"Image header format ({img.format}) does not match extension ({expected_format})."
                )
    except FileValidationError:
        raise
    except Exception as exc:
        raise FileValidationError(f"Corrupt or unsafe image file: {exc}") from exc


def _validate_docx_archive(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise FileValidationError("DOCX archive exceeds maximum allowed entry count.")
            total_uncompressed = 0
            names = set()
            for info in infos:
                # Guard against zip-slip path traversal
                if ".." in info.filename or info.filename.startswith(("/", "\\")):
                    raise FileValidationError("Unsafe path entry detected inside DOCX archive.")
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise FileValidationError("DOCX uncompressed content exceeds safety limit (possible zip bomb).")
                names.add(info.filename)
            if "[Content_Types].xml" not in names or not any(n.startswith("word/") for n in names):
                raise FileValidationError("ZIP archive does not contain required DOCX word/ structure.")
    except zipfile.BadZipFile as exc:
        raise FileValidationError("Uploaded .docx file is not a valid ZIP archive.") from exc


def validate_upload(filename: str, raw_bytes: bytes) -> ValidatedUpload:
    if not filename:
        raise FileValidationError("Filename is missing.")
    sanitized = sanitize_filename(filename)
    ext = Path(sanitized).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise FileValidationError(
            f"Unsupported file format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise FileValidationError("Uploaded file is empty.")
    if size_bytes > settings.max_upload_bytes:
        raise FileValidationError(
            f"File size ({size_bytes / (1024 * 1024):.2f} MB) exceeds limit of {settings.MAX_UPLOAD_MB} MB."
        )

    file_type, mime_type = _detect_magic_type(raw_bytes, ext)
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    return ValidatedUpload(
        sanitized_filename=sanitized,
        file_type=file_type,
        mime_type=mime_type,
        size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        raw_bytes=raw_bytes,
    )
