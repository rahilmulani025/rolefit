import re

from app.ai.schemas.candidate_profile import (
    CANDIDATE_PROFILE_SCHEMA_VERSION,
    CandidateProfileData,
    CandidateProfileWarning,
    CertificationEntry,
    EducationEntry,
    EvidenceReference,
    ExperienceEntry,
    ProjectEntry,
    TechnicalSkill,
)

_WS_RE = re.compile(r"\s+")


def _collapse(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def _text_in_corpus(needle: str | None, collapsed_corpus: str) -> bool:
    if not needle:
        return False
    cleaned = _collapse(needle)
    if len(cleaned) < 2:
        return False
    return cleaned in collapsed_corpus


def _filter_evidence(
    refs: list[EvidenceReference],
    collapsed_corpus: str,
    valid_section_ids: set[str],
) -> tuple[list[EvidenceReference], int]:
    valid: list[EvidenceReference] = []
    dropped = 0
    for ref in refs:
        if not _text_in_corpus(ref.source_excerpt, collapsed_corpus):
            dropped += 1
            continue
        section_id = ref.source_section_id if ref.source_section_id in valid_section_ids else None
        valid.append(ref.model_copy(update={"source_section_id": section_id}))
    return valid, dropped


def validate_and_ground_profile(
    profile: CandidateProfileData,
    *,
    grounding_corpus: str,
    valid_section_ids: set[str],
) -> CandidateProfileData:
    """Verify AI-extracted claims and evidence excerpts against the source resume."""
    collapsed_corpus = _collapse(grounding_corpus)
    warnings: list[CandidateProfileWarning] = list(profile.warnings)

    # Skills
    grounded_skills: list[TechnicalSkill] = []
    for skill in profile.technical_skills:
        valid_refs, dropped = _filter_evidence(
            skill.evidence_references, collapsed_corpus, valid_section_ids
        )
        name_found = _text_in_corpus(skill.name, collapsed_corpus)
        if not valid_refs and not name_found:
            warnings.append(
                CandidateProfileWarning(
                    code="unsupported_claim_removed",
                    message=f"Removed ungrounded skill '{skill.name}' not found in resume text.",
                    section="technical_skills",
                )
            )
            continue
        if not valid_refs and name_found:
            warnings.append(
                CandidateProfileWarning(
                    code="unverified_evidence_excerpt",
                    message=(
                        f"Skill '{skill.name}' appears in resume text "
                        "but lacked a verbatim excerpt."
                    ),
                    section="technical_skills",
                )
            )
        elif dropped > 0:
            warnings.append(
                CandidateProfileWarning(
                    code="unverified_evidence_excerpt",
                    message=f"Removed an unmatched evidence excerpt for skill '{skill.name}'.",
                    section="technical_skills",
                )
            )
        grounded_skills.append(
            skill.model_copy(update={"origin": "ai_extracted", "evidence_references": valid_refs})
        )

    # Education
    grounded_edu: list[EducationEntry] = []
    for edu in profile.education:
        valid_refs, _ = _filter_evidence(
            edu.evidence_references, collapsed_corpus, valid_section_ids
        )
        inst_found = _text_in_corpus(edu.institution, collapsed_corpus)
        if not valid_refs and not inst_found:
            warnings.append(
                CandidateProfileWarning(
                    code="unsupported_claim_removed",
                    message=f"Removed ungrounded education entry '{edu.institution}'.",
                    section="education",
                )
            )
            continue
        if not valid_refs:
            warnings.append(
                CandidateProfileWarning(
                    code="unverified_evidence_excerpt",
                    message=(
                        f"Education '{edu.institution}' needs review (missing verbatim excerpt)."
                    ),
                    section="education",
                )
            )
        grounded_edu.append(
            edu.model_copy(update={"origin": "ai_extracted", "evidence_references": valid_refs})
        )

    def ground_experiences(
        entries: list[ExperienceEntry], section_name: str
    ) -> list[ExperienceEntry]:
        kept: list[ExperienceEntry] = []
        for exp in entries:
            valid_refs, _ = _filter_evidence(
                exp.evidence_references, collapsed_corpus, valid_section_ids
            )
            org_or_title_found = _text_in_corpus(
                exp.organization, collapsed_corpus
            ) or _text_in_corpus(exp.job_title, collapsed_corpus)
            if not valid_refs and not org_or_title_found:
                warnings.append(
                    CandidateProfileWarning(
                        code="unsupported_claim_removed",
                        message=(
                            f"Removed ungrounded {section_name} entry "
                            f"'{exp.job_title} at {exp.organization}'."
                        ),
                        section=section_name,
                    )
                )
                continue
            if not valid_refs:
                warnings.append(
                    CandidateProfileWarning(
                        code="unverified_evidence_excerpt",
                        message=(
                            f"Entry '{exp.job_title} at {exp.organization}' needs review "
                            "(missing verbatim excerpt)."
                        ),
                        section=section_name,
                    )
                )
            kept.append(
                exp.model_copy(update={"origin": "ai_extracted", "evidence_references": valid_refs})
            )
        return kept

    grounded_work = ground_experiences(profile.work_experience, "work_experience")
    grounded_internships = ground_experiences(profile.internships, "internships")

    # Projects
    grounded_projects: list[ProjectEntry] = []
    for proj in profile.projects:
        valid_refs, _ = _filter_evidence(
            proj.evidence_references, collapsed_corpus, valid_section_ids
        )
        title_found = _text_in_corpus(proj.title, collapsed_corpus)
        if not valid_refs and not title_found:
            warnings.append(
                CandidateProfileWarning(
                    code="unsupported_claim_removed",
                    message=f"Removed ungrounded project '{proj.title}'.",
                    section="projects",
                )
            )
            continue
        if not valid_refs:
            warnings.append(
                CandidateProfileWarning(
                    code="unverified_evidence_excerpt",
                    message=f"Project '{proj.title}' needs review (missing verbatim excerpt).",
                    section="projects",
                )
            )
        grounded_projects.append(
            proj.model_copy(update={"origin": "ai_extracted", "evidence_references": valid_refs})
        )

    # Certifications
    grounded_certs: list[CertificationEntry] = []
    for cert in profile.certifications:
        valid_refs, _ = _filter_evidence(
            cert.evidence_references, collapsed_corpus, valid_section_ids
        )
        name_found = _text_in_corpus(cert.name, collapsed_corpus)
        if not valid_refs and not name_found:
            warnings.append(
                CandidateProfileWarning(
                    code="unsupported_claim_removed",
                    message=f"Removed ungrounded certification '{cert.name}'.",
                    section="certifications",
                )
            )
            continue
        if not valid_refs:
            warnings.append(
                CandidateProfileWarning(
                    code="unverified_evidence_excerpt",
                    message=f"Certification '{cert.name}' needs review (missing verbatim excerpt).",
                    section="certifications",
                )
            )
        grounded_certs.append(
            cert.model_copy(update={"origin": "ai_extracted", "evidence_references": valid_refs})
        )

    return profile.model_copy(
        update={
            "schema_version": CANDIDATE_PROFILE_SCHEMA_VERSION,
            "technical_skills": grounded_skills,
            "education": grounded_edu,
            "work_experience": grounded_work,
            "internships": grounded_internships,
            "projects": grounded_projects,
            "certifications": grounded_certs,
            "warnings": warnings[:50],
        }
    )
