from pathlib import Path
from typing import Any, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape


class ReportService:
    """Generates downloadable PDF forensic analysis reports using ReportLab."""

    def generate_pdf(
        self,
        output_path: Path,
        doc_info: Dict[str, Any],
        text_result: Dict[str, Any],
        image_result: Dict[str, Any],
        forensics: Dict[str, Any],
        rag_explanation: Dict[str, Any],
        limitations: List[str],
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pdf = SimpleDocTemplate(str(output_path), pagesize=letter, title="DocuDetect AI Forensic Report")
        styles = getSampleStyleSheet()
        h1 = styles["Heading1"]
        h2 = styles["Heading2"]
        body = styles["BodyText"]
        small = ParagraphStyle("Small", parent=body, fontSize=8.5, leading=11, textColor=colors.HexColor("#334155"))

        story: List[Any] = []
        story.append(Paragraph("DocuDetect AI — Document Forensic &amp; Authenticity Report", h1))
        story.append(
            Paragraph(
                "<b>Epistemic Notice:</b> Automated detector outputs reflect statistical pattern similarity, "
                "not proof of human or AI authorship. Observable metadata is strictly separated from inferred conclusions.",
                small,
            )
        )
        story.append(Spacer(1, 12))

        # Overview table
        meta_rows = [
            ["Document Name", escape(str(doc_info.get("original_filename", "")))],
            ["File Type / Pages", f"{doc_info.get('file_type', '').upper()} / {doc_info.get('page_count', 1)} page(s)"],
            ["SHA-256 Digest", escape(str(doc_info.get("sha256_hash", "")))[:32] + "..."],
            ["Text Detector Status", f"{text_result.get('model_status')} ({text_result.get('overall_label')})"],
            [
                "Calibrated Text Score",
                str(text_result.get("calibrated_ai_prob"))
                if text_result.get("calibrated_ai_prob") is not None
                else "Unavailable (no trained text model loaded)",
            ],
            ["Image Detector Status", str(image_result.get("model_status"))],
        ]
        table = Table(meta_rows, colWidths=[150, 380])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 14))

        # RAG Explanation
        story.append(Paragraph("RAG-Grounded Forensic Explanation", h2))
        story.append(Paragraph(f"<b>Summary:</b> {escape(str(rag_explanation.get('summary', '')))}", body))
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>Why Flagged / Status:</b> {escape(str(rag_explanation.get('why_flagged', '')))}", body))
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>Why Not Proof:</b> {escape(str(rag_explanation.get('why_not_proof', '')))}", body))
        story.append(Spacer(1, 12))

        # Paragraph Findings
        story.append(Paragraph("Paragraph-Level Analysis (Top 25)", h2))
        for p in text_result.get("paragraphs", [])[:25]:
            prob_str = f"{p['ai_probability']:.2f}" if p.get("ai_probability") is not None else "N/A"
            header = (
                f"<b>Paragraph {p['paragraph_index'] + 1}</b> | Class: {escape(p['classification'])} | "
                f"Calibrated Score: {prob_str} | Words: {p['word_count']}"
            )
            story.append(Paragraph(header, body))
            story.append(Paragraph(escape(p["text_excerpt"][:500]), small))
            story.append(Paragraph(f"<i>Note:</i> {escape(p['explanation'])}", small))
            story.append(Spacer(1, 6))

        # Image Forensics
        if image_result.get("images"):
            story.append(Paragraph("Image Authenticity &amp; Signal Forensics", h2))
            for img in image_result["images"]:
                prob_str = f"{img['synthetic_probability']:.2f}" if img.get("synthetic_probability") is not None else "N/A"
                sig = img.get("observable_signals_json", {})
                story.append(
                    Paragraph(
                        f"<b>Image {img['image_index'] + 1} ({escape(img['source_location'])})</b> — "
                        f"{img['width']}x{img['height']} {img['image_format']} | Class: {img['classification']} | "
                        f"Score: {prob_str} | ELA Mean: {sig.get('ela_residual_mean')} | FFT High-Freq: {sig.get('fft_high_freq_energy_ratio')}",
                        small,
                    )
                )
                story.append(Spacer(1, 4))

        # Metadata Forensics
        story.append(Paragraph("Container Metadata &amp; Structural Forensics", h2))
        obs = forensics.get("observable_metadata", {})
        story.append(Paragraph(f"<b>Observable Metadata:</b> {escape(str(obs))[:900]}", small))
        for inf in forensics.get("inferred_observations", []):
            story.append(
                Paragraph(
                    f"• <b>[{escape(inf.get('category', 'info'))}]</b> {escape(inf.get('observation', ''))} "
                    f"(Caveat: {escape(inf.get('caveat', ''))})",
                    small,
                )
            )
        story.append(Spacer(1, 10))

        # Limitations
        story.append(Paragraph("Model &amp; Methodological Limitations", h2))
        for lim in limitations:
            story.append(Paragraph(f"• {escape(lim)}", small))

        pdf.build(story)
        return output_path


report_service = ReportService()
