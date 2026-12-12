# RoleFit Document Rendering & Export Architecture (Milestone 7)

## Overview

Milestone 7 adds deterministic, ATS-friendly PDF and editable DOCX generation on top of saved `ResumeVersion` snapshots (`ResumeDocumentData` v1.0).

## Rendering Architecture

Backend modules live in `backend/app/services/documents/`:
- `schemas.py`: Typed formatting bounds, template metadata, design persistence, validation, and readability schemas.
- `template_registry.py`: Three built-in versioned templates (`classic` v1.0, `modern` v1.0, `graduate` v1.0) with conservative defaults.
- `document_layout.py`: Converts `ResumeDocumentData` + `FormattingSettings` + `section_order` into a normalized `PreparedResumeLayout` without exposing internal IDs, provenance, evidence references, or scoring metadata.
- `pdf_renderer.py`: Flowable ReportLab PDF generation (`reportlab_v1`) supporting A4 (default) and US Letter, automatic page breaks, `KeepTogether` orphan-heading prevention, optional page numbers, and markup escaping.
- `docx_renderer.py`: Native Word paragraph/heading/bullet-list generation via `python-docx` (`python_docx_v1`).
- `document_validator.py`: Post-render validation using PyMuPDF (`fitz`) + M3 `parse_pdf`/`parse_docx`/`detect_sections` to verify file signatures, page bounds, candidate name, section headings, technical punctuation (`C++`, `C#`, `.NET`, `Node.js`), and zero internal metadata leakage.
- `readability_assessor.py`: Reuses M5 `score_ats_readability` (`rolefit_score_v1`) on actual extracted text from the generated PDF/DOCX, returning a `ReadabilityReport` with explicit limitations and non-guarantee disclaimer.
- `export_service.py`: Coordinates design persistence (`resume_designs`), on-demand preview (`POST /preview`), validated binary export (`POST /exports`) with persisted `resume_exports` metadata, and immutable version cloning (`POST /clone-version`).

## Font Handling & Known Limitations

- **PDF**: Uses standard PDF Base-14 embedded equivalents (`Helvetica` / `Times-Roman`) with WinAnsi smart-punctuation normalization. Accented Latin characters (e.g., `é`, `á`, `ü`) are preserved; characters outside WinAnsi (`ord > 255`) trigger an actionable warning recommending DOCX.
- **DOCX**: Uses native Word font declarations (`Arial`, `Calibri`, `Times New Roman`, `Georgia`) with full Unicode support. Page count is explicitly `null` because Word/LibreOffice pagination cannot be measured without a desktop layout engine.
- **No external services**: No HTML-to-PDF screenshotters, no LLM formatting calls, and no unlicensed bundled font files.
