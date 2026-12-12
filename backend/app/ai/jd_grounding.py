import re

from app.ai.schemas.job_analysis import (
    JOB_REQUIREMENTS_SCHEMA_VERSION,
    ExtractedRequirement,
    JobEvidenceReference,
    JobRequirementsData,
)

_WS_RE = re.compile(r"\s+")
_EXPLICIT_YEARS_RE = re.compile(r"\b\d+(?:\.\d+)?\s*\+?\s*(?:to|-|–)?\s*\d*\s*years?\b", re.I)


def _collapse(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def _in_jd(needle: str | None, collapsed_jd: str) -> bool:
    if not needle:
        return False
    c = _collapse(needle)
    return len(c) >= 2 and c in collapsed_jd


def _ground_list(
    items: list[ExtractedRequirement],
    *,
    prefix: str,
    category: str,
    priority: str,
    collapsed_jd: str,
    has_explicit_years: bool,
    warnings: list[str],
) -> list[ExtractedRequirement]:
    kept: list[ExtractedRequirement] = []
    seen_descriptions: set[str] = set()

    for item in items:
        desc_key = _collapse(item.description)
        if not desc_key or desc_key in seen_descriptions:
            continue

        valid_evidence = [
            JobEvidenceReference(source_excerpt=ev.source_excerpt, line_hint=ev.line_hint)
            for ev in item.evidence
            if _in_jd(ev.source_excerpt, collapsed_jd)
        ]
        desc_found = _in_jd(item.description, collapsed_jd)

        if not valid_evidence and not desc_found:
            warnings.append(
                f"Removed ungrounded {category} requirement '{item.description}' not found in JD."
            )
            continue

        min_years = item.min_years
        if min_years is not None and not has_explicit_years:
            min_years = None
            warnings.append(
                f"Cleared inferred years on '{item.description}' (no numeric years in JD)."
            )

        seen_descriptions.add(desc_key)
        idx = len(kept) + 1
        kept.append(
            item.model_copy(
                update={
                    "id": f"{prefix}_{idx}",
                    "category": category,
                    "priority": priority,
                    "min_years": min_years,
                    "evidence": valid_evidence,
                }
            )
        )
    return kept


def validate_and_ground_job_requirements(
    data: JobRequirementsData, raw_jd_text: str
) -> JobRequirementsData:
    """Validate extracted job requirements against the original job description text."""
    collapsed_jd = _collapse(raw_jd_text)
    has_explicit_years = bool(_EXPLICIT_YEARS_RE.search(raw_jd_text))
    warnings = list(data.warnings)

    min_exp_years = data.minimum_experience_years
    if min_exp_years is not None and not has_explicit_years:
        min_exp_years = None
        warnings.append("Cleared inferred minimum_experience_years (no explicit years in JD).")

    req_tech = _ground_list(
        data.required_technical_skills,
        prefix="req_tech",
        category="technical_skill",
        priority="required",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    pref_tech = _ground_list(
        data.preferred_technical_skills,
        prefix="pref_tech",
        category="technical_skill",
        priority="preferred",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    req_soft = _ground_list(
        data.required_soft_skills,
        prefix="req_soft",
        category="soft_skill",
        priority="required",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    pref_soft = _ground_list(
        data.preferred_soft_skills,
        prefix="pref_soft",
        category="soft_skill",
        priority="preferred",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    exp_reqs = _ground_list(
        data.experience_requirements,
        prefix="exp",
        category="experience",
        priority="required",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    edu_reqs = _ground_list(
        data.education_requirements,
        prefix="edu",
        category="education",
        priority="required",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    certs = _ground_list(
        data.certifications,
        prefix="cert",
        category="certification",
        priority="preferred",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    resps = _ground_list(
        data.responsibilities,
        prefix="resp",
        category="responsibility",
        priority="contextual",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    domains = _ground_list(
        data.domain_knowledge,
        prefix="dom",
        category="domain_knowledge",
        priority="preferred",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )
    others = _ground_list(
        data.other_requirements,
        prefix="other",
        category="other",
        priority="contextual",
        collapsed_jd=collapsed_jd,
        has_explicit_years=has_explicit_years,
        warnings=warnings,
    )

    # Deduplicate and ground keywords against JD text.
    seen_kw: set[str] = set()
    grounded_keywords: list[str] = []
    for kw in data.relevant_keywords:
        cleaned = kw.strip()
        key = _collapse(cleaned)
        if cleaned and key not in seen_kw and key in collapsed_jd:
            seen_kw.add(key)
            grounded_keywords.append(cleaned)

    return data.model_copy(
        update={
            "schema_version": JOB_REQUIREMENTS_SCHEMA_VERSION,
            "minimum_experience_years": min_exp_years,
            "required_technical_skills": req_tech,
            "preferred_technical_skills": pref_tech,
            "required_soft_skills": req_soft,
            "preferred_soft_skills": pref_soft,
            "experience_requirements": exp_reqs,
            "education_requirements": edu_reqs,
            "certifications": certs,
            "responsibilities": resps,
            "domain_knowledge": domains,
            "relevant_keywords": grounded_keywords,
            "other_requirements": others,
            "warnings": warnings[:40],
        }
    )
