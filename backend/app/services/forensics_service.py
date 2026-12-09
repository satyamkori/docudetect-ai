from datetime import datetime
import io
import re
from typing import Any, Dict, List, Optional
import fitz  # PyMuPDF
from docx import Document as DocxDocument
from PIL import ExifTags, Image

PDF_DATE_RE = re.compile(r"^D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?")


def _parse_pdf_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    m = PDF_DATE_RE.match(value.strip())
    if not m:
        return None
    parts = [int(p) if p else 1 for p in m.groups()[:3]] + [int(p) if p else 0 for p in m.groups()[3:]]
    try:
        return datetime(*parts)
    except ValueError:
        return None


class ForensicsService:
    """
    Extracts observable document metadata & structural properties and separates them
    strictly from inferred forensic observations. Never claims metadata proves AI authorship.
    """

    def analyze(self, raw_bytes: bytes, file_type: str) -> Dict[str, Any]:
        if file_type == "pdf":
            return self._analyze_pdf(raw_bytes)
        if file_type == "docx":
            return self._analyze_docx(raw_bytes)
        if file_type == "image":
            return self._analyze_image(raw_bytes)
        return self._analyze_txt(raw_bytes)

    def _analyze_pdf(self, raw_bytes: bytes) -> Dict[str, Any]:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        meta = doc.metadata or {}
        eof_markers = raw_bytes.count(b"%%EOF")

        fonts_seen = set()
        page_dimensions = set()
        embedded_image_details: List[Dict[str, Any]] = []
        seen_xrefs = set()

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            rect = page.rect
            page_dimensions.add((round(rect.width, 1), round(rect.height, 1)))
            for f in page.get_fonts(full=True):
                if len(f) >= 4 and f[3]:
                    fonts_seen.add(str(f[3]))
            for img in page.get_images(full=True):
                xref = img[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    info = doc.extract_image(xref)
                    embedded_image_details.append(
                        {
                            "xref": xref,
                            "page": page_idx + 1,
                            "ext": info.get("ext"),
                            "width": info.get("width"),
                            "height": info.get("height"),
                            "colorspace": info.get("cs-name"),
                        }
                    )
                except Exception:
                    pass

        created_dt = _parse_pdf_date(meta.get("creationDate"))
        mod_dt = _parse_pdf_date(meta.get("modDate"))
        delta_seconds = None
        if created_dt and mod_dt:
            delta_seconds = abs((mod_dt - created_dt).total_seconds())

        observable = {
            "container": "PDF",
            "page_count": len(doc),
            "title": meta.get("title") or None,
            "author": meta.get("author") or None,
            "creator_tool": meta.get("creator") or None,
            "producer_library": meta.get("producer") or None,
            "creation_date_raw": meta.get("creationDate") or None,
            "modification_date_raw": meta.get("modDate") or None,
            "timestamp_delta_seconds": delta_seconds,
            "eof_incremental_marker_count": eof_markers,
            "distinct_fonts": sorted(fonts_seen)[:50],
            "distinct_font_count": len(fonts_seen),
            "distinct_page_sizes": [f"{w}x{h}pt" for w, h in sorted(page_dimensions)],
            "embedded_image_count": len(embedded_image_details),
            "embedded_images": embedded_image_details[:20],
        }

        inferred: List[Dict[str, str]] = []
        if eof_markers > 1:
            inferred.append(
                {
                    "category": "editing_trace",
                    "severity": "info",
                    "observation": f"Detected {eof_markers} PDF %%EOF markers, indicating incremental saves/modifications after initial export.",
                    "caveat": "Incremental updates are common in normal PDF annotation, signing, or re-saving workflows and do not indicate AI generation.",
                }
            )
        if delta_seconds is not None and delta_seconds > 300:
            inferred.append(
                {
                    "category": "timestamp_delta",
                    "severity": "info",
                    "observation": f"CreationDate and ModDate differ by {delta_seconds / 60:.1f} minutes.",
                    "caveat": "Timestamp differences reflect post-creation editing or timezone/export behavior, not authorship identity.",
                }
            )
        if len(fonts_seen) > 10:
            inferred.append(
                {
                    "category": "font_diversity",
                    "severity": "low",
                    "observation": f"Document references {len(fonts_seen)} distinct font subsets, which can occur when pasting from multiple sources.",
                    "caveat": "Multi-font PDFs also appear naturally in academic papers with math/code blocks.",
                }
            )
        if len(page_dimensions) > 1:
            inferred.append(
                {
                    "category": "layout_inconsistency",
                    "severity": "low",
                    "observation": f"Multiple distinct page sizes found ({len(page_dimensions)} variants), consistent with merged PDF sections.",
                    "caveat": "Merged documents may combine appendices or slides with main text.",
                }
            )
        if not meta.get("author") and not meta.get("creator"):
            inferred.append(
                {
                    "category": "stripped_metadata",
                    "severity": "info",
                    "observation": "Author and Creator metadata fields are absent (possibly stripped or exported by a minimal generator).",
                    "caveat": "Privacy tools, browsers, and print-to-PDF drivers routinely omit metadata.",
                }
            )

        return {
            "observable_metadata": observable,
            "inferred_observations": inferred,
            "epistemic_note": "Metadata reflects file container history and tooling, NOT whether text or images were authored by AI.",
        }

    def _analyze_docx(self, raw_bytes: bytes) -> Dict[str, Any]:
        doc = DocxDocument(io.BytesIO(raw_bytes))
        cp = doc.core_properties
        fonts = set()
        styles = set()
        for p in doc.paragraphs:
            if p.style and p.style.name:
                styles.add(p.style.name)
            for run in p.runs:
                if run.font and run.font.name:
                    fonts.add(run.font.name)

        delta_seconds = None
        if cp.created and cp.modified:
            delta_seconds = abs((cp.modified - cp.created).total_seconds())

        observable = {
            "container": "DOCX",
            "author": cp.author or None,
            "last_modified_by": cp.last_modified_by or None,
            "revision": cp.revision,
            "created": cp.created.isoformat() if cp.created else None,
            "modified": cp.modified.isoformat() if cp.modified else None,
            "timestamp_delta_seconds": delta_seconds,
            "distinct_explicit_fonts": sorted(fonts),
            "distinct_paragraph_styles": sorted(styles),
            "paragraph_count": len(doc.paragraphs),
            "table_count": len(doc.tables),
        }

        inferred: List[Dict[str, str]] = []
        if len(fonts) > 4:
            inferred.append(
                {
                    "category": "font_inconsistency",
                    "severity": "low",
                    "observation": f"Found {len(fonts)} explicit run-level font overrides ({', '.join(sorted(fonts)[:6])}).",
                    "caveat": "Run-level font changes often result from pasting formatted web/LLM text or manual formatting.",
                }
            )
        if cp.revision and cp.revision <= 1 and len(doc.paragraphs) > 15:
            inferred.append(
                {
                    "category": "low_revision_count",
                    "severity": "info",
                    "observation": f"Document has {len(doc.paragraphs)} paragraphs with revision count {cp.revision}.",
                    "caveat": "A single-revision DOCX may reflect bulk export (e.g., Markdown/HTML-to-DOCX) or copy-paste, not necessarily AI authorship.",
                }
            )

        return {
            "observable_metadata": observable,
            "inferred_observations": inferred,
            "epistemic_note": "DOCX properties record office suite metadata and styling; they cannot establish human vs AI authorship.",
        }

    def _analyze_image(self, raw_bytes: bytes) -> Dict[str, Any]:
        exif_summary: Dict[str, Any] = {}
        with Image.open(io.BytesIO(raw_bytes)) as img:
            w, h = img.size
            fmt = img.format
            mode = img.mode
            raw_exif = img.getexif()
            if raw_exif:
                for tag_id, val in raw_exif.items():
                    tag = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if tag in {"Make", "Model", "Software", "DateTime", "DateTimeOriginal", "Artist"}:
                        exif_summary[tag] = str(val)[:120]

        observable = {
            "container": f"IMAGE ({fmt})",
            "width": w,
            "height": h,
            "color_mode": mode,
            "exif_fields_present": list(exif_summary.keys()),
            "exif_values": exif_summary,
        }
        inferred: List[Dict[str, str]] = []
        if not exif_summary:
            inferred.append(
                {
                    "category": "missing_exif",
                    "severity": "info",
                    "observation": "No camera EXIF metadata (Make/Model/DateTimeOriginal) found.",
                    "caveat": "Web downloads, screenshots, messaging apps, and social platforms strip EXIF data from real photographs too.",
                }
            )
        elif "Software" in exif_summary:
            inferred.append(
                {
                    "category": "software_tag",
                    "severity": "info",
                    "observation": f"EXIF Software tag reports: {exif_summary['Software']}",
                    "caveat": "Software tags can be edited or added by routine image editors.",
                }
            )

        return {
            "observable_metadata": observable,
            "inferred_observations": inferred,
            "epistemic_note": "Image metadata is easily stripped or spoofed and never proves real or synthetic origin.",
        }

    def _analyze_txt(self, raw_bytes: bytes) -> Dict[str, Any]:
        has_crlf = b"\r\n" in raw_bytes
        has_lf = b"\n" in raw_bytes
        has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
        observable = {
            "container": "TXT",
            "byte_length": len(raw_bytes),
            "utf8_bom_present": has_bom,
            "line_endings": "mixed" if (has_crlf and b"\n" in raw_bytes.replace(b"\r\n", b"")) else ("CRLF" if has_crlf else ("LF" if has_lf else "none")),
        }
        return {
            "observable_metadata": observable,
            "inferred_observations": [
                {
                    "category": "plain_text_container",
                    "severity": "info",
                    "observation": "Plain text files carry no author, font, or creation timestamp metadata.",
                    "caveat": "Analysis relies strictly on text-level stylometrics and calibrated NLP models when available.",
                }
            ],
            "epistemic_note": "Plain text containers lack structural metadata.",
        }


forensics_service = ForensicsService()
