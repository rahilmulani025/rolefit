from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from app.services.documents.document_layout import PreparedResumeLayout
from app.services.documents.schemas import FontFamily, FormattingSettings

PDF_RENDERER_VERSION = "reportlab_v1"

_FONT_MAP: dict[FontFamily, tuple[str, str]] = {
    "helvetica": ("Helvetica", "Helvetica-Bold"),
    "calibri": ("Helvetica", "Helvetica-Bold"),
    "times": ("Times-Roman", "Times-Bold"),
    "georgia": ("Times-Roman", "Times-Bold"),
}

_WINANSI_REPLACEMENTS = str.maketrans(
    {
        "\u2013": "-",
        "\u2014": "--",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u00a0": " ",
    }
)


def _pdf_safe_text(raw: str, warnings: list[str]) -> str:
    normalized = raw.translate(_WINANSI_REPLACEMENTS)
    unsupported = sorted({ch for ch in normalized if ord(ch) > 255})
    if unsupported:
        warnings.append(
            "Some non-Latin characters cannot be represented in standard PDF Base-14 fonts "
            f"and were substituted ({''.join(unsupported[:5])}). Use DOCX for full Unicode."
        )
        normalized = "".join(ch if ord(ch) <= 255 else "?" for ch in normalized)
    return escape(normalized)


def render_pdf_bytes(
    *,
    layout: PreparedResumeLayout,
    formatting: FormattingSettings,
) -> tuple[bytes, list[str]]:
    warnings: list[str] = list(layout.warnings)
    if formatting.font_family in ("calibri", "georgia"):
        warnings.append(
            f"PDF renderer uses standard embedded PDF equivalent for '{formatting.font_family}'."
        )

    regular_font, bold_font = _FONT_MAP[formatting.font_family]
    page_size = A4 if formatting.page_size == "a4" else LETTER
    accent = colors.HexColor(formatting.accent_color)
    ink = colors.HexColor("#172033")
    muted = colors.HexColor("#475569")

    body_size = formatting.body_font_size
    leading = round(body_size * formatting.line_spacing, 2)
    heading_size = formatting.heading_font_size

    name_style = ParagraphStyle(
        "CandidateName",
        fontName=bold_font,
        fontSize=max(heading_size + 4.5, 16.0),
        leading=max(heading_size + 7.5, 20.0),
        textColor=accent if layout.template_id != "classic" else ink,
        spaceAfter=3,
    )
    contact_style = ParagraphStyle(
        "ContactLine",
        fontName=regular_font,
        fontSize=max(body_size - 1.0, 8.5),
        leading=max((body_size - 1.0) * 1.25, 11.0),
        textColor=muted,
        spaceAfter=6,
    )
    section_heading_style = ParagraphStyle(
        "SectionHeading",
        fontName=bold_font,
        fontSize=heading_size,
        leading=heading_size * 1.25,
        textColor=accent,
        spaceBefore=formatting.section_spacing_pt,
        spaceAfter=3,
        keepWithNext=True,
    )
    entry_title_style = ParagraphStyle(
        "EntryTitle",
        fontName=bold_font,
        fontSize=body_size,
        leading=leading,
        textColor=ink,
        spaceBefore=3,
        spaceAfter=1,
        keepWithNext=True,
    )
    entry_sub_style = ParagraphStyle(
        "EntrySub",
        fontName=regular_font,
        fontSize=max(body_size - 0.5, 8.5),
        leading=leading,
        textColor=muted,
        spaceAfter=2,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "BodyText",
        fontName=regular_font,
        fontSize=body_size,
        leading=leading,
        textColor=ink,
        spaceAfter=2.5,
    )
    bullet_style = ParagraphStyle(
        "BulletText",
        fontName=regular_font,
        fontSize=body_size,
        leading=leading,
        textColor=ink,
        leftIndent=14,
        firstLineIndent=-8,
        spaceAfter=2,
    )

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        topMargin=formatting.margins.top,
        bottomMargin=formatting.margins.bottom,
        leftMargin=formatting.margins.left,
        rightMargin=formatting.margins.right,
        title=f"{layout.candidate_name} - Resume",
        author="RoleFit",
    )

    story = []
    story.append(Paragraph(_pdf_safe_text(layout.candidate_name, warnings), name_style))

    all_contact = [*layout.contact_parts, *layout.links]
    if all_contact:
        contact_line = "  |  ".join(_pdf_safe_text(item, warnings) for item in all_contact)
        story.append(Paragraph(contact_line, contact_style))

    story.append(HRFlowable(width="100%", thickness=0.9, color=accent, spaceAfter=4))

    for sec in layout.sections:
        sec_heading = Paragraph(
            _pdf_safe_text(sec.heading.upper(), warnings), section_heading_style
        )
        sec_rule = HRFlowable(
            width="100%",
            thickness=0.5,
            color=colors.HexColor("#CBD5E1"),
            spaceAfter=4,
        )
        story.append(KeepTogether([sec_heading, sec_rule]))

        for para in sec.paragraphs:
            story.append(Paragraph(_pdf_safe_text(para, warnings), body_style))

        for entry in sec.entries:
            header_parts = []
            if entry.title:
                title_text = _pdf_safe_text(entry.title, warnings)
                if entry.subtitle:
                    title_text += f" — {_pdf_safe_text(entry.subtitle, warnings)}"
                header_parts.append(Paragraph(title_text, entry_title_style))
            elif entry.subtitle:
                header_parts.append(
                    Paragraph(_pdf_safe_text(entry.subtitle, warnings), entry_title_style)
                )

            if entry.date_range:
                header_parts.append(
                    Paragraph(_pdf_safe_text(entry.date_range, warnings), entry_sub_style)
                )

            if entry.description:
                header_parts.append(
                    Paragraph(_pdf_safe_text(entry.description, warnings), body_style)
                )

            if header_parts:
                if entry.bullets:
                    # Keep entry header together with its first bullet to prevent orphan headings
                    first_bullet = Paragraph(
                        f"-  {_pdf_safe_text(entry.bullets[0], warnings)}", bullet_style
                    )
                    story.append(KeepTogether([*header_parts, first_bullet]))
                    for bullet in entry.bullets[1:]:
                        story.append(
                            Paragraph(f"-  {_pdf_safe_text(bullet, warnings)}", bullet_style)
                        )
                else:
                    story.append(KeepTogether(header_parts))
            else:
                for bullet in entry.bullets:
                    story.append(Paragraph(f"-  {_pdf_safe_text(bullet, warnings)}", bullet_style))

            if entry.meta_line:
                story.append(Paragraph(_pdf_safe_text(entry.meta_line, warnings), entry_sub_style))

        story.append(Spacer(1, max(formatting.section_spacing_pt * 0.25, 2.0)))

    def _draw_page_number(canvas_obj, doc_obj):
        if not formatting.show_page_numbers:
            return
        canvas_obj.saveState()
        canvas_obj.setFont(regular_font, 8.5)
        canvas_obj.setFillColor(muted)
        canvas_obj.drawRightString(
            page_size[0] - formatting.margins.right,
            max(formatting.margins.bottom * 0.45, 18.0),
            f"Page {doc_obj.page}",
        )
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_draw_page_number, onLaterPages=_draw_page_number)
    return buffer.getvalue(), list(dict.fromkeys(warnings))
