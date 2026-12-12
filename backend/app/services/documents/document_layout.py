import re
from dataclasses import dataclass, field

from app.ai.schemas.optimization import DEFAULT_SECTION_ORDER, ResumeDocumentData
from app.services.documents.schemas import FormattingSettings, OutputFormat, TemplateId

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

SECTION_TITLES: dict[str, str] = {
    "professional_summary": "Professional Summary",
    "technical_skills": "Technical Skills",
    "soft_skills": "Soft Skills",
    "work_experience": "Work Experience",
    "internships": "Internships",
    "projects": "Projects",
    "education": "Education",
    "certifications": "Certifications",
    "achievements": "Achievements",
    "publications": "Publications",
    "languages": "Languages",
}


@dataclass(frozen=True)
class PreparedEntry:
    title: str
    subtitle: str | None = None
    date_range: str | None = None
    description: str | None = None
    bullets: list[str] = field(default_factory=list)
    meta_line: str | None = None


@dataclass(frozen=True)
class PreparedSection:
    section_id: str
    heading: str
    paragraphs: list[str] = field(default_factory=list)
    entries: list[PreparedEntry] = field(default_factory=list)


@dataclass(frozen=True)
class PreparedResumeLayout:
    template_id: TemplateId
    candidate_name: str
    contact_parts: list[str]
    links: list[str]
    sections: list[PreparedSection]
    warnings: list[str] = field(default_factory=list)


def safe_export_filename(
    candidate_name: str | None,
    target_role: str | None,
    output_format: OutputFormat,
) -> str:
    parts = [
        p.strip()
        for p in [candidate_name or "Candidate", target_role or "Resume"]
        if p and p.strip()
    ]
    raw = "_".join(parts)
    cleaned = _SAFE_FILENAME_RE.sub("_", raw).strip("._")
    if not cleaned:
        cleaned = "RoleFit_Resume"
    return f"{cleaned[:120]}.{output_format}"


def _format_dates(start: str | None, end: str | None) -> str | None:
    s = (start or "").strip()
    e = (end or "").strip()
    if s and e:
        return f"{s} – {e}"
    return s or e or None


def prepare_resume_layout(
    *,
    doc: ResumeDocumentData,
    template_id: TemplateId,
    formatting: FormattingSettings,
    section_order: list[str] | None = None,
) -> PreparedResumeLayout:
    hidden = set(formatting.hidden_sections or [])
    candidate_name = (doc.contact_information.full_name or "").strip() or "Candidate"

    contact_parts = [
        part.strip()
        for part in [
            doc.contact_information.email,
            doc.contact_information.phone,
            doc.contact_information.location,
        ]
        if part and part.strip()
    ]
    links = [lnk.strip() for lnk in doc.contact_information.links if lnk and lnk.strip()]

    # Build map of non-empty sections without exposing internal IDs/provenance/evidence.
    section_map: dict[str, PreparedSection] = {}

    if (
        doc.professional_summary
        and doc.professional_summary.strip()
        and "professional_summary" not in hidden
    ):
        section_map["professional_summary"] = PreparedSection(
            section_id="professional_summary",
            heading=SECTION_TITLES["professional_summary"],
            paragraphs=[doc.professional_summary.strip()],
        )

    if doc.technical_skills and "technical_skills" not in hidden:
        skill_names = [s.name.strip() for s in doc.technical_skills if s.name and s.name.strip()]
        if skill_names:
            section_map["technical_skills"] = PreparedSection(
                section_id="technical_skills",
                heading=SECTION_TITLES["technical_skills"],
                paragraphs=[", ".join(skill_names)],
            )

    if doc.soft_skills and "soft_skills" not in hidden:
        items = [s.text.strip() for s in doc.soft_skills if s.text and s.text.strip()]
        if items:
            section_map["soft_skills"] = PreparedSection(
                section_id="soft_skills",
                heading=SECTION_TITLES["soft_skills"],
                paragraphs=[", ".join(items)],
            )

    if doc.work_experience and "work_experience" not in hidden:
        entries = [
            PreparedEntry(
                title=exp.job_title.strip(),
                subtitle=exp.organization.strip(),
                date_range=_format_dates(exp.start_date, exp.end_date),
                description=exp.description.strip() if exp.description else None,
                bullets=[
                    *[r.strip() for r in exp.responsibilities if r.strip()],
                    *[a.strip() for a in exp.achievements if a.strip()],
                ],
                meta_line=f"Technologies: {', '.join(exp.technologies)}"
                if exp.technologies
                else None,
            )
            for exp in doc.work_experience
        ]
        section_map["work_experience"] = PreparedSection(
            section_id="work_experience",
            heading=SECTION_TITLES["work_experience"],
            entries=entries,
        )

    if doc.internships and "internships" not in hidden:
        entries = [
            PreparedEntry(
                title=intern.job_title.strip(),
                subtitle=intern.organization.strip(),
                date_range=_format_dates(intern.start_date, intern.end_date),
                description=intern.description.strip() if intern.description else None,
                bullets=[
                    *[r.strip() for r in intern.responsibilities if r.strip()],
                    *[a.strip() for a in intern.achievements if a.strip()],
                ],
                meta_line=f"Technologies: {', '.join(intern.technologies)}"
                if intern.technologies
                else None,
            )
            for intern in doc.internships
        ]
        section_map["internships"] = PreparedSection(
            section_id="internships",
            heading=SECTION_TITLES["internships"],
            entries=entries,
        )

    if doc.projects and "projects" not in hidden:
        entries = [
            PreparedEntry(
                title=proj.title.strip(),
                description=proj.description.strip() if proj.description else None,
                bullets=[
                    *[r.strip() for r in proj.responsibilities if r.strip()],
                    *[o.strip() for o in proj.outcomes if o.strip()],
                ],
                meta_line=f"Technologies: {', '.join(proj.technologies)}"
                if proj.technologies
                else None,
            )
            for proj in doc.projects
        ]
        section_map["projects"] = PreparedSection(
            section_id="projects",
            heading=SECTION_TITLES["projects"],
            entries=entries,
        )

    if doc.education and "education" not in hidden:
        entries = []
        for edu in doc.education:
            degree_line = " — ".join(
                p.strip() for p in [edu.degree, edu.specialization] if p and p.strip()
            )
            grade_line = f"Grade: {edu.grade.strip()}" if edu.grade and edu.grade.strip() else None
            entries.append(
                PreparedEntry(
                    title=edu.institution.strip(),
                    subtitle=degree_line or None,
                    date_range=_format_dates(edu.start_date, edu.end_date),
                    meta_line=grade_line,
                )
            )
        section_map["education"] = PreparedSection(
            section_id="education",
            heading=SECTION_TITLES["education"],
            entries=entries,
        )

    if doc.certifications and "certifications" not in hidden:
        entries = [
            PreparedEntry(
                title=cert.name.strip(),
                subtitle=cert.issuer.strip() if cert.issuer else None,
                date_range=_format_dates(cert.issue_date, cert.expiry_date),
            )
            for cert in doc.certifications
        ]
        section_map["certifications"] = PreparedSection(
            section_id="certifications",
            heading=SECTION_TITLES["certifications"],
            entries=entries,
        )

    for key in ("achievements", "publications", "languages"):
        raw_list = getattr(doc, key, [])
        if raw_list and key not in hidden:
            texts = [item.text.strip() for item in raw_list if item.text and item.text.strip()]
            if texts:
                section_map[key] = PreparedSection(
                    section_id=key,
                    heading=SECTION_TITLES[key],
                    entries=[PreparedEntry(title="", bullets=texts)] if key != "languages" else [],
                    paragraphs=[", ".join(texts)] if key == "languages" else [],
                )

    additional_ordered: list[PreparedSection] = []
    if doc.additional_sections and "additional_sections" not in hidden:
        for add in doc.additional_sections:
            items = [i.strip() for i in add.content_items if i and i.strip()]
            if items:
                additional_ordered.append(
                    PreparedSection(
                        section_id=add.id,
                        heading=add.heading.strip() or "Additional Information",
                        entries=[PreparedEntry(title="", bullets=items)],
                    )
                )

    requested_order = section_order or doc.section_order or DEFAULT_SECTION_ORDER
    ordered_sections: list[PreparedSection] = []
    seen: set[str] = set()
    for sec_id in requested_order:
        if sec_id == "additional_sections":
            ordered_sections.extend(additional_ordered)
            seen.add(sec_id)
        elif sec_id in section_map and sec_id not in seen:
            ordered_sections.append(section_map[sec_id])
            seen.add(sec_id)

    # Preserve any non-empty section omitted from custom section_order unless explicitly hidden.
    for sec_id, sec in section_map.items():
        if sec_id not in seen:
            ordered_sections.append(sec)
    if "additional_sections" not in seen and additional_ordered:
        ordered_sections.extend(additional_ordered)

    return PreparedResumeLayout(
        template_id=template_id,
        candidate_name=candidate_name,
        contact_parts=contact_parts,
        links=links,
        sections=ordered_sections,
    )
