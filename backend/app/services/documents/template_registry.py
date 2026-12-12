from app.ai.schemas.optimization import DEFAULT_SECTION_ORDER
from app.services.documents.schemas import (
    FormattingSettings,
    MarginsPt,
    TemplateId,
    TemplateMetadata,
)

GRADUATE_SECTION_ORDER: list[str] = [
    "professional_summary",
    "education",
    "projects",
    "technical_skills",
    "internships",
    "work_experience",
    "certifications",
    "achievements",
    "publications",
    "languages",
    "soft_skills",
    "additional_sections",
]

TEMPLATE_REGISTRY: dict[TemplateId, TemplateMetadata] = {
    "classic": TemplateMetadata(
        template_id="classic",
        template_name="RoleFit Classic",
        template_version="1.0",
        description=(
            "Traditional single-column layout with conservative serif typography, "
            "clear section rules, and dark navy accents."
        ),
        recommended_use="Conventional corporate, finance, operations, and general roles.",
        supported_page_sizes=["a4", "letter"],
        supported_font_families=["times", "helvetica", "georgia", "calibri"],
        default_font_size=10.5,
        default_heading_size=12.5,
        default_accent_color="#0B2545",
        default_margins=MarginsPt(top=44.0, bottom=44.0, left=48.0, right=48.0),
        default_section_spacing=10.0,
        default_line_spacing=1.2,
        recommended_section_order=list(DEFAULT_SECTION_ORDER),
        supported_customizations=[
            "page_size",
            "font_family",
            "body_font_size",
            "heading_font_size",
            "accent_color",
            "margins",
            "section_spacing_pt",
            "line_spacing",
            "section_order",
            "show_page_numbers",
            "hidden_sections",
        ],
    ),
    "modern": TemplateMetadata(
        template_id="modern",
        template_name="RoleFit Modern",
        template_version="1.0",
        description=(
            "Contemporary single-column layout with crisp sans-serif typography, "
            "balanced spacing, and restrained teal accents."
        ),
        recommended_use="Software engineering, product, analytics, and modern tech roles.",
        supported_page_sizes=["a4", "letter"],
        supported_font_families=["helvetica", "calibri", "times", "georgia"],
        default_font_size=10.5,
        default_heading_size=12.5,
        default_accent_color="#009B8E",
        default_margins=MarginsPt(top=42.0, bottom=42.0, left=46.0, right=46.0),
        default_section_spacing=11.0,
        default_line_spacing=1.22,
        recommended_section_order=list(DEFAULT_SECTION_ORDER),
        supported_customizations=[
            "page_size",
            "font_family",
            "body_font_size",
            "heading_font_size",
            "accent_color",
            "margins",
            "section_spacing_pt",
            "line_spacing",
            "section_order",
            "show_page_numbers",
            "hidden_sections",
        ],
    ),
    "graduate": TemplateMetadata(
        template_id="graduate",
        template_name="RoleFit Graduate",
        template_version="1.0",
        description=(
            "Education- and project-forward single-column layout designed for students "
            "and recent graduates without penalizing limited employment history."
        ),
        recommended_use="Students, internships, and early-career / fresh-graduate applications.",
        supported_page_sizes=["a4", "letter"],
        supported_font_families=["helvetica", "calibri", "times", "georgia"],
        default_font_size=10.5,
        default_heading_size=12.5,
        default_accent_color="#0B2545",
        default_margins=MarginsPt(top=42.0, bottom=42.0, left=46.0, right=46.0),
        default_section_spacing=10.0,
        default_line_spacing=1.2,
        recommended_section_order=list(GRADUATE_SECTION_ORDER),
        supported_customizations=[
            "page_size",
            "font_family",
            "body_font_size",
            "heading_font_size",
            "accent_color",
            "margins",
            "section_spacing_pt",
            "line_spacing",
            "section_order",
            "show_page_numbers",
            "hidden_sections",
        ],
    ),
}


def get_template_metadata(template_id: TemplateId) -> TemplateMetadata:
    return TEMPLATE_REGISTRY[template_id]


def default_formatting_for_template(template_id: TemplateId) -> FormattingSettings:
    meta = TEMPLATE_REGISTRY[template_id]
    return FormattingSettings(
        page_size="a4",
        font_family=meta.supported_font_families[0],
        body_font_size=meta.default_font_size,
        heading_font_size=meta.default_heading_size,
        accent_color=meta.default_accent_color,
        margins=meta.default_margins.model_copy(),
        section_spacing_pt=meta.default_section_spacing,
        line_spacing=meta.default_line_spacing,
        show_page_numbers=False,
        hidden_sections=[],
    )


def list_templates() -> list[TemplateMetadata]:
    return [
        TEMPLATE_REGISTRY["classic"],
        TEMPLATE_REGISTRY["modern"],
        TEMPLATE_REGISTRY["graduate"],
    ]
