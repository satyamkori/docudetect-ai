# Document Container Metadata & Structural Forensics

Source ID: DOC-FORENSICS-05

## Separating Observable Metadata from Inferred Conclusions
PDF and DOCX containers store technical provenance fields that support workflow auditing, not authorship proof:

1. **PDF Metadata & Structure**:
   - `Creator` and `Producer` fields identify the authoring application and PDF export library (e.g., Microsoft Word, LaTeX/pdfTeX, Chrome headless, ReportLab).
   - `CreationDate` vs `ModDate` deltas and multiple `%%EOF` incremental-update markers indicate post-export annotations, digital signatures, or edits.
   - High font diversity or mixed page dimensions can reflect multi-source merging or pasted content, but also occur legitimately in technical reports with figures and appendices.

2. **DOCX Core Properties**:
   - `author`, `last_modified_by`, `revision`, and `created`/`modified` timestamps reflect office-client saves.
   - A low revision count on a long document may indicate bulk conversion (e.g., Markdown/HTML export or pasting), not necessarily AI generation.

3. **Metadata Fragility**:
   - Metadata is trivially stripped by privacy tools, browser print-to-PDF, or re-saving, and can be edited manually. Absence of metadata is a neutral structural fact, never evidence of deception or AI authorship.
