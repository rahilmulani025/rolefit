import re
from typing import Protocol

from app.ai.schemas.candidate_profile import CandidateProfileData, EntryOrigin
from app.ai.schemas.optimization import (
    DEFAULT_SECTION_ORDER,
    RESUME_DOCUMENT_SCHEMA_VERSION,
    ContactInformationBlock,
    DocumentAdditionalSection,
    DocumentCertificationEntry,
    DocumentEducationEntry,
    DocumentExperienceEntry,
    DocumentProjectEntry,
    DocumentProvenance,
    DocumentSkillItem,
    DocumentTextItem,
    ResumeDocumentData,
)
from app.schemas.resume import DetectedSection

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
_URL_RE = re.compile(r"https?://[^\s,;|]+|(?:linkedin\.com|github\.com)/[^\s,;|]+", re.I)


class RecommendationLike(Protocol):
    id: object
    category: str
    target_section_id: str
    target_entry_id: str | None
    operation_type: str
    original_content: str | None
    suggested_content: str
    user_edited_content: str | None
    validation_status: str
    review_status: str


def _map_origin(origin: EntryOrigin) -> DocumentProvenance:
    if origin == "user_added":
        return "user_added"
    if origin == "user_corrected":
        return "user_corrected"
    return "ai_extracted"


def _extract_local_contact(detected_sections: list[DetectedSection]) -> ContactInformationBlock:
    contact_sections = [
        sec for sec in detected_sections if sec.section_type == "contact_information"
    ]
    if not contact_sections:
        return ContactInformationBlock()

    raw_text = "\n".join(sec.content for sec in contact_sections if sec.content)
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    email_match = _EMAIL_RE.search(raw_text)
    phone_match = _PHONE_RE.search(raw_text)
    links = list(dict.fromkeys(_URL_RE.findall(raw_text)))[:15]

    full_name: str | None = None
    for line in lines:
        if (
            not _EMAIL_RE.search(line)
            and not _PHONE_RE.search(line)
            and not _URL_RE.search(line)
            and len(line.split()) <= 5
        ):
            full_name = line[:200]
            break

    return ContactInformationBlock(
        full_name=full_name,
        email=email_match.group(0)[:254] if email_match else None,
        phone=phone_match.group(0).strip()[:60] if phone_match else None,
        links=links,
        raw_lines=lines[:20],
    )


def build_baseline_document(
    *,
    detected_sections: list[DetectedSection],
    profile: CandidateProfileData,
) -> ResumeDocumentData:
    contact = _extract_local_contact(detected_sections)

    technical_skills = [
        DocumentSkillItem(
            id=f"skill-{idx}",
            name=item.name,
            category=item.category,
            origin=_map_origin(item.origin),
            evidence_references=list(item.evidence_references),
        )
        for idx, item in enumerate(profile.technical_skills, start=1)
    ]
    soft_skills = [
        DocumentTextItem(id=f"soft-{idx}", text=text, origin="ai_extracted")
        for idx, text in enumerate(profile.soft_skills, start=1)
    ]
    education = [
        DocumentEducationEntry(
            id=f"edu-{idx}",
            institution=item.institution,
            degree=item.degree,
            specialization=item.specialization,
            start_date=item.start_date,
            end_date=item.end_date,
            grade=item.grade,
            origin=_map_origin(item.origin),
            evidence_references=list(item.evidence_references),
        )
        for idx, item in enumerate(profile.education, start=1)
    ]
    work_experience = [
        DocumentExperienceEntry(
            id=f"exp-{idx}",
            organization=item.organization,
            job_title=item.job_title,
            start_date=item.start_date,
            end_date=item.end_date,
            description=item.description,
            responsibilities=list(item.responsibilities),
            technologies=list(item.technologies),
            achievements=list(item.achievements),
            origin=_map_origin(item.origin),
            evidence_references=list(item.evidence_references),
        )
        for idx, item in enumerate(profile.work_experience, start=1)
    ]
    internships = [
        DocumentExperienceEntry(
            id=f"intern-{idx}",
            organization=item.organization,
            job_title=item.job_title,
            start_date=item.start_date,
            end_date=item.end_date,
            description=item.description,
            responsibilities=list(item.responsibilities),
            technologies=list(item.technologies),
            achievements=list(item.achievements),
            origin=_map_origin(item.origin),
            evidence_references=list(item.evidence_references),
        )
        for idx, item in enumerate(profile.internships, start=1)
    ]
    projects = [
        DocumentProjectEntry(
            id=f"proj-{idx}",
            title=item.title,
            description=item.description,
            technologies=list(item.technologies),
            responsibilities=list(item.responsibilities),
            outcomes=list(item.outcomes),
            links=list(item.links),
            origin=_map_origin(item.origin),
            evidence_references=list(item.evidence_references),
        )
        for idx, item in enumerate(profile.projects, start=1)
    ]
    certifications = [
        DocumentCertificationEntry(
            id=f"cert-{idx}",
            name=item.name,
            issuer=item.issuer,
            issue_date=item.issue_date,
            expiry_date=item.expiry_date,
            origin=_map_origin(item.origin),
            evidence_references=list(item.evidence_references),
        )
        for idx, item in enumerate(profile.certifications, start=1)
    ]
    achievements = [
        DocumentTextItem(id=f"ach-{idx}", text=text, origin="ai_extracted")
        for idx, text in enumerate(profile.achievements, start=1)
    ]
    publications = [
        DocumentTextItem(id=f"pub-{idx}", text=text, origin="ai_extracted")
        for idx, text in enumerate(profile.publications, start=1)
    ]
    languages = [
        DocumentTextItem(id=f"lang-{idx}", text=text, origin="ai_extracted")
        for idx, text in enumerate(profile.languages, start=1)
    ]

    additional_sections: list[DocumentAdditionalSection] = []
    if profile.additional_information:
        additional_sections.append(
            DocumentAdditionalSection(
                id="add-profile-info",
                heading="Additional Information",
                section_type="additional_information",
                content_items=list(profile.additional_information),
                origin="ai_extracted",
            )
        )
    for idx, sec in enumerate(detected_sections, start=1):
        if sec.section_type in ("interests", "unclassified") and sec.content.strip():
            lines = [line.strip() for line in sec.content.splitlines() if line.strip()]
            additional_sections.append(
                DocumentAdditionalSection(
                    id=f"add-raw-{idx}",
                    heading=sec.heading or sec.section_type.replace("_", " ").title(),
                    section_type=sec.section_type,
                    content_items=lines[:40],
                    origin="original_resume",
                )
            )

    return ResumeDocumentData(
        schema_version=RESUME_DOCUMENT_SCHEMA_VERSION,
        contact_information=contact,
        professional_summary=profile.professional_summary,
        technical_skills=technical_skills,
        soft_skills=soft_skills,
        education=education,
        work_experience=work_experience,
        internships=internships,
        projects=projects,
        certifications=certifications,
        achievements=achievements,
        publications=publications,
        languages=languages,
        additional_sections=additional_sections,
        section_order=list(DEFAULT_SECTION_ORDER),
    )


def sanitize_document_for_ai(doc: ResumeDocumentData) -> dict:
    """Return a JSON-serializable dict with local contact information stripped."""
    payload = doc.model_dump(mode="json")
    payload.pop("contact_information", None)
    return payload


def _apply_replace_text(
    doc: ResumeDocumentData,
    *,
    section_id: str,
    entry_id: str | None,
    original_content: str | None,
    new_text: str,
    provenance: DocumentProvenance,
) -> bool:
    if section_id == "professional_summary":
        doc.professional_summary = new_text
        return True

    if section_id in ("work_experience", "internships"):
        entries = doc.work_experience if section_id == "work_experience" else doc.internships
        for entry in entries:
            if entry_id and entry.id != entry_id:
                continue
            if original_content:
                for i, resp in enumerate(entry.responsibilities):
                    if resp.strip() == original_content.strip():
                        entry.responsibilities[i] = new_text
                        entry.origin = provenance
                        return True
                for i, ach in enumerate(entry.achievements):
                    if ach.strip() == original_content.strip():
                        entry.achievements[i] = new_text
                        entry.origin = provenance
                        return True
            if (
                entry.description
                and original_content
                and entry.description.strip() == original_content.strip()
            ):
                entry.description = new_text
                entry.origin = provenance
                return True
            if entry_id == entry.id:
                entry.description = new_text
                entry.origin = provenance
                return True
        return False

    if section_id == "projects":
        for proj in doc.projects:
            if entry_id and proj.id != entry_id:
                continue
            if original_content:
                for i, resp in enumerate(proj.responsibilities):
                    if resp.strip() == original_content.strip():
                        proj.responsibilities[i] = new_text
                        proj.origin = provenance
                        return True
                for i, out in enumerate(proj.outcomes):
                    if out.strip() == original_content.strip():
                        proj.outcomes[i] = new_text
                        proj.origin = provenance
                        return True
            if entry_id == proj.id or (
                original_content
                and proj.description
                and proj.description.strip() == original_content.strip()
            ):
                proj.description = new_text
                proj.origin = provenance
                return True
        return False

    if section_id == "technical_skills":
        for skill in doc.technical_skills:
            if (entry_id and skill.id == entry_id) or (
                original_content and skill.name.strip().lower() == original_content.strip().lower()
            ):
                skill.name = new_text[:100]
                skill.origin = provenance
                return True
        return False

    text_lists = {
        "soft_skills": doc.soft_skills,
        "achievements": doc.achievements,
        "publications": doc.publications,
        "languages": doc.languages,
    }
    if section_id in text_lists:
        items = text_lists[section_id]
        for item in items:
            if (entry_id and item.id == entry_id) or (
                original_content and item.text.strip() == original_content.strip()
            ):
                item.text = new_text[:500]
                item.origin = provenance
                return True
    return False


def apply_accepted_recommendations(
    *,
    baseline: ResumeDocumentData,
    recommendations: list[RecommendationLike],
) -> tuple[ResumeDocumentData, list[str]]:
    doc = baseline.model_copy(deep=True)
    warnings: list[str] = []
    touched_targets: set[tuple[str, str | None, str | None]] = set()

    for rec in recommendations:
        if rec.review_status not in ("accepted", "edited"):
            continue
        if rec.validation_status == "rejected_unsupported":
            warnings.append(
                f"Skipped recommendation {rec.id} because its factual validation "
                "status is rejected_unsupported."
            )
            continue
        if rec.operation_type in ("advisory_only", "request_clarification"):
            continue

        effective_text = (
            rec.user_edited_content.strip()
            if rec.review_status == "edited" and rec.user_edited_content
            else rec.suggested_content.strip()
        )
        if not effective_text:
            continue

        provenance: DocumentProvenance = (
            "optimization_edited" if rec.review_status == "edited" else "optimization_accepted"
        )
        target_key = (
            rec.target_section_id,
            rec.target_entry_id,
            rec.original_content.strip() if rec.original_content else None,
        )
        if target_key in touched_targets and rec.operation_type == "replace_text":
            warnings.append(
                f"Multiple accepted recommendations targeted {rec.target_section_id}"
                f"{f'/{rec.target_entry_id}' if rec.target_entry_id else ''}; "
                "applied latest in sequence."
            )
        touched_targets.add(target_key)

        if rec.operation_type == "replace_text":
            applied = _apply_replace_text(
                doc,
                section_id=rec.target_section_id,
                entry_id=rec.target_entry_id,
                original_content=rec.original_content,
                new_text=effective_text,
                provenance=provenance,
            )
            if not applied:
                warnings.append(
                    f"Could not locate target '{rec.target_section_id}"
                    f"{f'/{rec.target_entry_id}' if rec.target_entry_id else ''}' "
                    f"for recommendation {rec.id}."
                )
        elif rec.operation_type == "add_supported_entry":
            if rec.target_section_id == "technical_skills":
                existing = {s.name.strip().lower() for s in doc.technical_skills}
                for token in [t.strip() for t in re.split(r"[,;\n]+", effective_text) if t.strip()]:
                    if token.lower() not in existing:
                        doc.technical_skills.append(
                            DocumentSkillItem(
                                id=f"skill-{len(doc.technical_skills) + 1}",
                                name=token[:100],
                                origin=provenance,
                            )
                        )
                        existing.add(token.lower())
            elif (
                rec.target_section_id in ("work_experience", "internships") and rec.target_entry_id
            ):
                entries = (
                    doc.work_experience
                    if rec.target_section_id == "work_experience"
                    else doc.internships
                )
                for entry in entries:
                    if entry.id == rec.target_entry_id:
                        if effective_text not in entry.responsibilities:
                            entry.responsibilities.append(effective_text)
                            entry.origin = provenance
                        break
            elif rec.target_section_id == "achievements":
                doc.achievements.append(
                    DocumentTextItem(
                        id=f"ach-{len(doc.achievements) + 1}",
                        text=effective_text[:500],
                        origin=provenance,
                    )
                )
        elif rec.operation_type == "remove_redundant_content":
            if rec.target_section_id in ("work_experience", "internships") and rec.target_entry_id:
                entries = (
                    doc.work_experience
                    if rec.target_section_id == "work_experience"
                    else doc.internships
                )
                for entry in entries:
                    if entry.id == rec.target_entry_id and rec.original_content:
                        entry.responsibilities = [
                            r
                            for r in entry.responsibilities
                            if r.strip() != rec.original_content.strip()
                        ]
                        entry.origin = provenance
                        break
            elif rec.target_section_id == "technical_skills" and rec.target_entry_id:
                doc.technical_skills = [
                    s for s in doc.technical_skills if s.id != rec.target_entry_id
                ]
        elif rec.operation_type == "reorder_section":
            requested = [
                part.strip()
                for part in re.split(r"[,;\n]+", effective_text)
                if part.strip() in DEFAULT_SECTION_ORDER
            ]
            if requested:
                seen = set(requested)
                remainder = [sec for sec in doc.section_order if sec not in seen]
                doc.section_order = [*requested, *remainder]
        elif rec.operation_type == "reorganize_skills":
            # Supports "Category: Skill1, Skill2" lines or reordered skill names
            order_names = [
                t.strip().lower() for t in re.split(r"[,;\n]+", effective_text) if t.strip()
            ]
            if order_names:
                rank = {name: idx for idx, name in enumerate(order_names)}
                doc.technical_skills.sort(
                    key=lambda s: rank.get(s.name.strip().lower(), len(order_names))
                )

    return doc, warnings


def render_document_to_text(doc: ResumeDocumentData) -> str:
    """Render ResumeDocumentData into clean normalized plain text for comparable scoring."""
    chunks: list[str] = []
    if doc.professional_summary:
        chunks.append("Professional Summary")
        chunks.append(doc.professional_summary)
    if doc.technical_skills:
        chunks.append("Technical Skills")
        chunks.append(", ".join(s.name for s in doc.technical_skills))
    if doc.soft_skills:
        chunks.append("Soft Skills")
        chunks.append(", ".join(s.text for s in doc.soft_skills))
    if doc.work_experience:
        chunks.append("Work Experience")
        for exp in doc.work_experience:
            chunks.append(f"{exp.job_title} at {exp.organization}")
            if exp.description:
                chunks.append(exp.description)
            chunks.extend(exp.responsibilities)
            chunks.extend(exp.achievements)
            if exp.technologies:
                chunks.append("Technologies: " + ", ".join(exp.technologies))
    if doc.internships:
        chunks.append("Internships")
        for intern in doc.internships:
            chunks.append(f"{intern.job_title} at {intern.organization}")
            if intern.description:
                chunks.append(intern.description)
            chunks.extend(intern.responsibilities)
            chunks.extend(intern.achievements)
            if intern.technologies:
                chunks.append("Technologies: " + ", ".join(intern.technologies))
    if doc.projects:
        chunks.append("Projects")
        for proj in doc.projects:
            chunks.append(proj.title)
            if proj.description:
                chunks.append(proj.description)
            chunks.extend(proj.responsibilities)
            chunks.extend(proj.outcomes)
            if proj.technologies:
                chunks.append("Technologies: " + ", ".join(proj.technologies))
    if doc.education:
        chunks.append("Education")
        for edu in doc.education:
            chunks.append(
                " ".join(p for p in [edu.degree, edu.specialization, edu.institution] if p)
            )
    if doc.certifications:
        chunks.append("Certifications")
        for cert in doc.certifications:
            chunks.append(cert.name)
    if doc.achievements:
        chunks.append("Achievements")
        chunks.extend(a.text for a in doc.achievements)
    if doc.publications:
        chunks.append("Publications")
        chunks.extend(p.text for p in doc.publications)
    if doc.languages:
        chunks.append("Languages")
        chunks.extend(lang.text for lang in doc.languages)
    return "\n".join(line.strip() for line in chunks if line and line.strip())
