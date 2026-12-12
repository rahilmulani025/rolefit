from io import BytesIO

from docx import Document
from docx.shared import Inches, Pt, RGBColor

from app.services.documents.document_layout import PreparedResumeLayout
from app.services.documents.schemas import FontFamily, FormattingSettings

DOCX_RENDERER_VERSION = "python_docx_v1"

_WORD_FONT_MAP: dict[FontFamily, str] = {
    "helvetica": "Arial",
    "calibri": "Calibri",
    "times": "Times New Roman",
    "georgia": "Georgia",
}


def _hex_to_rgb(hex_color: str) -> RGBColor:
    cleaned = hex_color.lstrip("#")
    return RGBColor(int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def render_docx_bytes(
    *,
    layout: PreparedResumeLayout,
    formatting: FormattingSettings,
) -> tuple[bytes, list[str]]:
    warnings: list[str] = list(layout.warnings)
    doc = Document()

    section = doc.sections[0]
    if formatting.page_size == "a4":
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
    else:
        section.page_width = Inches(8.5)
        section.page_height = Inches(11.0)

    section.top_margin = Pt(formatting.margins.top)
    section.bottom_margin = Pt(formatting.margins.bottom)
    section.left_margin = Pt(formatting.margins.left)
    section.right_margin = Pt(formatting.margins.right)

    font_name = _WORD_FONT_MAP[formatting.font_family]
    accent_rgb = _hex_to_rgb(formatting.accent_color)
    ink_rgb = RGBColor(0x17, 0x20, 0x33)
    muted_rgb = RGBColor(0x47, 0x55, 0x69)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = font_name
    normal_style.font.size = Pt(formatting.body_font_size)
    normal_style.font.color.rgb = ink_rgb

    # Candidate name heading
    name_para = doc.add_paragraph()
    name_para.paragraph_format.space_before = Pt(0)
    name_para.paragraph_format.space_after = Pt(2)
    name_run = name_para.add_run(layout.candidate_name)
    name_run.bold = True
    name_run.font.name = font_name
    name_run.font.size = Pt(max(formatting.heading_font_size + 4.0, 16.0))
    name_run.font.color.rgb = accent_rgb if layout.template_id != "classic" else ink_rgb

    all_contact = [*layout.contact_parts, *layout.links]
    if all_contact:
        c_para = doc.add_paragraph()
        c_para.paragraph_format.space_before = Pt(0)
        c_para.paragraph_format.space_after = Pt(6)
        c_run = c_para.add_run(" | ".join(all_contact))
        c_run.font.name = font_name
        c_run.font.size = Pt(max(formatting.body_font_size - 1.0, 8.5))
        c_run.font.color.rgb = muted_rgb

    for sec in layout.sections:
        h_para = doc.add_heading(sec.heading, level=1)
        h_para.paragraph_format.space_before = Pt(formatting.section_spacing_pt)
        h_para.paragraph_format.space_after = Pt(3)
        h_para.paragraph_format.keep_with_next = True
        for run in h_para.runs:
            run.font.name = font_name
            run.font.size = Pt(formatting.heading_font_size)
            run.font.bold = True
            run.font.color.rgb = accent_rgb

        for para_text in sec.paragraphs:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = formatting.line_spacing
            r = p.add_run(para_text)
            r.font.name = font_name
            r.font.size = Pt(formatting.body_font_size)

        for entry in sec.entries:
            if entry.title or entry.subtitle:
                e_para = doc.add_paragraph()
                e_para.paragraph_format.space_before = Pt(3)
                e_para.paragraph_format.space_after = Pt(1)
                e_para.paragraph_format.keep_with_next = True
                label = entry.title
                if entry.subtitle:
                    label = f"{label} — {entry.subtitle}" if label else entry.subtitle
                r = e_para.add_run(label)
                r.bold = True
                r.font.name = font_name
                r.font.size = Pt(formatting.body_font_size)

            if entry.date_range:
                d_para = doc.add_paragraph()
                d_para.paragraph_format.space_before = Pt(0)
                d_para.paragraph_format.space_after = Pt(2)
                d_para.paragraph_format.keep_with_next = True
                dr = d_para.add_run(entry.date_range)
                dr.font.name = font_name
                dr.font.size = Pt(max(formatting.body_font_size - 0.5, 8.5))
                dr.font.color.rgb = muted_rgb

            if entry.description:
                desc_p = doc.add_paragraph()
                desc_p.paragraph_format.space_before = Pt(0)
                desc_p.paragraph_format.space_after = Pt(2)
                desc_p.paragraph_format.line_spacing = formatting.line_spacing
                dr2 = desc_p.add_run(entry.description)
                dr2.font.name = font_name
                dr2.font.size = Pt(formatting.body_font_size)

            for bullet in entry.bullets:
                bp = doc.add_paragraph(style="List Bullet")
                bp.paragraph_format.space_before = Pt(0)
                bp.paragraph_format.space_after = Pt(1.5)
                bp.paragraph_format.line_spacing = formatting.line_spacing
                br = bp.add_run(bullet)
                br.font.name = font_name
                br.font.size = Pt(formatting.body_font_size)

            if entry.meta_line:
                mp = doc.add_paragraph()
                mp.paragraph_format.space_before = Pt(0)
                mp.paragraph_format.space_after = Pt(2)
                mr = mp.add_run(entry.meta_line)
                mr.font.name = font_name
                mr.font.size = Pt(max(formatting.body_font_size - 0.5, 8.5))
                mr.font.color.rgb = muted_rgb

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue(), list(dict.fromkeys(warnings))
