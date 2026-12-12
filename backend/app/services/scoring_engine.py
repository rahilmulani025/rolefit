import re
from datetime import date
from typing import Literal

from app.ai.schemas.candidate_profile import CandidateProfileData, ExperienceEntry
from app.ai.schemas.job_analysis import (
    SCORING_VERSION,
    JobRequirementsData,
    RequirementMatchResult,
)
from app.services.skill_normalizer import normalize_skill_token, skill_aliases_for, term_in_text

DEFAULT_WEIGHTS: dict[str, float] = {
    "skills": 0.40,
    "experience": 0.25,
    "keywords": 0.20,
    "ats_readability": 0.15,
}

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


def _parse_year_month(raw: str | None, *, is_end: bool = False) -> tuple[int, int] | None:
    if not raw:
        return None
    cleaned = raw.strip().lower()
    if cleaned in {"present", "current", "now", "ongoing"}:
        today = date.today()
        return today.year, today.month

    m_iso = re.match(r"^(\d{4})-(\d{1,2})", cleaned)
    if m_iso:
        y, m = int(m_iso.group(1)), int(m_iso.group(2))
        if 1970 <= y <= 2100 and 1 <= m <= 12:
            return y, m

    m_mon = re.match(r"^([a-z]+)\s+(\d{4})$", cleaned)
    if m_mon and m_mon.group(1) in _MONTHS:
        return int(m_mon.group(2)), _MONTHS[m_mon.group(1)]

    m_year = re.match(r"^(\d{4})$", cleaned)
    if m_year:
        y = int(m_year.group(1))
        if 1970 <= y <= 2100:
            return y, (12 if is_end else 1)
    return None


def calculate_non_overlapping_experience_months(
    work_experience: list[ExperienceEntry],
    internships: list[ExperienceEntry],
) -> tuple[int | None, bool]:
    """Sum non-overlapping months from sufficiently supported employment/internship dates.

    Projects are intentionally excluded from employment duration.
    """
    intervals: list[tuple[int, int]] = []
    ambiguous = False

    for entry in [*work_experience, *internships]:
        start = _parse_year_month(entry.start_date, is_end=False)
        end = _parse_year_month(entry.end_date, is_end=True)
        if start is None or end is None:
            ambiguous = True
            continue
        s_idx = start[0] * 12 + (start[1] - 1)
        e_idx = end[0] * 12 + (end[1] - 1)
        if e_idx < s_idx:
            ambiguous = True
            continue
        intervals.append((s_idx, e_idx + 1))

    if not intervals:
        return (None if ambiguous else 0), ambiguous

    intervals.sort()
    merged: list[list[int]] = [[intervals[0][0], intervals[0][1]]]
    for start_m, end_m in intervals[1:]:
        if start_m <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end_m)
        else:
            merged.append([start_m, end_m])

    total_months = sum(end_m - start_m for start_m, end_m in merged)
    return total_months, ambiguous


def _match_value(classification: str) -> float | None:
    return {
        "matched": 1.0,
        "underrepresented": 1.0,
        "partial_match": 0.5,
        "not_evidenced": 0.0,
        "not_assessable": None,
    }.get(classification)


def score_skills_alignment(matches: list[RequirementMatchResult]) -> tuple[float | None, dict]:
    skill_matches = [m for m in matches if m.category == "technical_skill"]
    weighted_sum = 0.0
    total_weight = 0.0
    excluded = 0

    for m in skill_matches:
        val = _match_value(m.classification)
        if val is None:
            excluded += 1
            continue
        w = 2.0 if m.priority == "required" else 1.0
        weighted_sum += w * val
        total_weight += w

    if total_weight == 0.0:
        return None, {"total_skills": len(skill_matches), "excluded": excluded}

    score = round(100.0 * weighted_sum / total_weight, 2)
    return score, {
        "total_skills": len(skill_matches),
        "applicable_weight": total_weight,
        "excluded": excluded,
    }


def score_experience_alignment(
    *,
    profile: CandidateProfileData,
    requirements: JobRequirementsData,
    matches: list[RequirementMatchResult],
) -> tuple[float | None, dict]:
    exp_matches = [m for m in matches if m.category in {"experience", "education", "certification"}]
    months, ambiguous = calculate_non_overlapping_experience_months(
        profile.work_experience, profile.internships
    )
    candidate_years = round(months / 12.0, 2) if months is not None else None
    req_years = requirements.minimum_experience_years

    sub_scores: list[float] = []
    if req_years is not None and req_years > 0:
        if candidate_years is not None:
            ratio = min(1.0, candidate_years / req_years)
            sub_scores.append(round(ratio * 100.0, 2))
        else:
            # Duration cannot be assessed cleanly from ambiguous dates.
            pass
    elif req_years == 0 or (
        req_years is None and not any(m.category == "experience" for m in exp_matches)
    ):
        # Fresher / entry-level role without explicit prior years requirement.
        if profile.work_experience or profile.internships or profile.projects:
            sub_scores.append(100.0)

    for m in exp_matches:
        val = _match_value(m.classification)
        if val is not None:
            sub_scores.append(val * 100.0)

    if not sub_scores:
        return None, {
            "required_years": req_years,
            "candidate_years": candidate_years,
            "ambiguous_dates": ambiguous,
        }

    score = round(sum(sub_scores) / len(sub_scores), 2)
    return score, {
        "required_years": req_years,
        "candidate_years": candidate_years,
        "ambiguous_dates": ambiguous,
        "assessed_items": len(sub_scores),
    }


def score_keyword_alignment(
    *,
    requirements: JobRequirementsData,
    normalized_resume_text: str,
    profile: CandidateProfileData,
) -> tuple[float | None, dict]:
    seen_canon: set[str] = set()
    unique_keywords: list[str] = []
    for kw in requirements.relevant_keywords:
        canon = normalize_skill_token(kw)
        if canon and canon not in seen_canon:
            seen_canon.add(canon)
            unique_keywords.append(kw)

    if not unique_keywords:
        return None, {"total_keywords": 0}

    profile_text = " ".join([s.name for s in profile.technical_skills])
    present_in_resume: list[str] = []
    supported_but_absent: list[str] = []
    unsupported: list[str] = []

    for kw in unique_keywords:
        aliases = skill_aliases_for(kw)
        in_resume = any(term_in_text(a, normalized_resume_text) for a in aliases)
        if in_resume:
            present_in_resume.append(kw)
        elif any(term_in_text(a, profile_text) for a in aliases):
            supported_but_absent.append(kw)
        else:
            unsupported.append(kw)

    score = round(100.0 * len(present_in_resume) / len(unique_keywords), 2)
    return score, {
        "total_keywords": len(unique_keywords),
        "present_in_resume": present_in_resume,
        "supported_but_absent": supported_but_absent,
        "unsupported": unsupported,
    }


def score_ats_readability(
    *,
    normalized_text: str,
    detected_sections: list[dict],
    extraction_metadata: dict,
    extraction_warnings: list[dict],
) -> tuple[float, dict]:
    is_image_only = bool(extraction_metadata.get("is_image_only", False))
    char_count = int(extraction_metadata.get("char_count", len(normalized_text)))
    checks: list[dict] = []
    points = 0.0

    # Check 1: Machine-readable text (35 pts)
    if not is_image_only and char_count >= 150:
        points += 35.0
        checks.append({"check": "machine_readable_text", "passed": True, "points": 35})
    elif not is_image_only and char_count > 0:
        points += 15.0
        checks.append({"check": "machine_readable_text", "passed": True, "points": 15})
    else:
        checks.append({"check": "machine_readable_text", "passed": False, "points": 0})

    # Check 2: Recognizable section headings (30 pts)
    recognized = [s for s in detected_sections if s.get("section_type") != "unclassified"]
    if len(recognized) >= 3:
        points += 30.0
        checks.append({"check": "recognized_sections", "passed": True, "points": 30})
    elif len(recognized) >= 1:
        points += 15.0
        checks.append({"check": "recognized_sections", "passed": True, "points": 15})
    else:
        checks.append({"check": "recognized_sections", "passed": False, "points": 0})

    # Check 3: Core career content extracted (20 pts)
    types = {s.get("section_type") for s in recognized}
    if types & {"work_experience", "internships", "projects", "education", "technical_skills"}:
        points += 20.0
        checks.append({"check": "core_career_sections", "passed": True, "points": 20})
    else:
        checks.append({"check": "core_career_sections", "passed": False, "points": 0})

    # Check 4: Low parser warning count (15 pts)
    warn_count = len(extraction_warnings)
    if warn_count <= 1:
        points += 15.0
        checks.append({"check": "low_extraction_warnings", "passed": True, "points": 15})
    elif warn_count <= 3:
        points += 8.0
        checks.append({"check": "low_extraction_warnings", "passed": True, "points": 8})
    else:
        checks.append({"check": "low_extraction_warnings", "passed": False, "points": 0})

    return round(points, 2), {"checks": checks, "warning_count": warn_count}


def interpret_score(
    score: float | None,
) -> Literal[
    "strong_alignment",
    "good_alignment",
    "moderate_alignment",
    "limited_alignment",
    "insufficient_evidence",
]:
    if score is None:
        return "insufficient_evidence"
    if score >= 85.0:
        return "strong_alignment"
    if score >= 70.0:
        return "good_alignment"
    if score >= 50.0:
        return "moderate_alignment"
    return "limited_alignment"


def compute_rolefit_score(
    *,
    profile: CandidateProfileData,
    requirements: JobRequirementsData,
    matches: list[RequirementMatchResult],
    normalized_resume_text: str,
    detected_sections: list[dict],
    extraction_metadata: dict,
    extraction_warnings: list[dict],
) -> dict:
    """Compute deterministic component scores, weights, overall score, gaps, and actions."""
    skills_score, skills_meta = score_skills_alignment(matches)
    exp_score, exp_meta = score_experience_alignment(
        profile=profile, requirements=requirements, matches=matches
    )
    kw_score, kw_meta = score_keyword_alignment(
        requirements=requirements,
        normalized_resume_text=normalized_resume_text,
        profile=profile,
    )
    ats_score, ats_meta = score_ats_readability(
        normalized_text=normalized_resume_text,
        detected_sections=detected_sections,
        extraction_metadata=extraction_metadata,
        extraction_warnings=extraction_warnings,
    )

    raw_components: dict[str, float | None] = {
        "skills": skills_score,
        "experience": exp_score,
        "keywords": kw_score,
        "ats_readability": ats_score,
    }

    applicable_weight_sum = sum(
        DEFAULT_WEIGHTS[k] for k, v in raw_components.items() if v is not None
    )
    effective_weights: dict[str, float] = {}
    if applicable_weight_sum > 0:
        for k, v in raw_components.items():
            effective_weights[k] = (
                round(DEFAULT_WEIGHTS[k] / applicable_weight_sum, 4) if v is not None else 0.0
            )
        overall_score: float | None = round(
            sum(
                (DEFAULT_WEIGHTS[k] / applicable_weight_sum) * v
                for k, v in raw_components.items()
                if v is not None
            ),
            2,
        )
    else:
        for k in raw_components:
            effective_weights[k] = 0.0
        overall_score = None

    interpretation = interpret_score(overall_score)
    not_assessable = [k for k, v in raw_components.items() if v is None]

    # Gap analysis
    gap_analysis = {
        "matched": [m.model_dump() for m in matches if m.classification == "matched"],
        "partial_matches": [m.model_dump() for m in matches if m.classification == "partial_match"],
        "not_evidenced": [m.model_dump() for m in matches if m.classification == "not_evidenced"],
        "underrepresented": [
            m.model_dump() for m in matches if m.classification == "underrepresented"
        ],
        "not_assessable": [m.model_dump() for m in matches if m.classification == "not_assessable"],
    }

    # Evidence-based improvement opportunities (never invent unsupported skills)
    opportunities: list[dict] = []
    for m in matches:
        if m.classification == "underrepresented":
            opportunities.append(
                {
                    "category": "highlight_existing_skill",
                    "priority": "high" if m.priority == "required" else "medium",
                    "title": f"Surface '{m.description}' more prominently in your resume",
                    "rationale": m.explanation,
                    "requirement_id": m.requirement_id,
                }
            )
        elif m.classification == "partial_match":
            opportunities.append(
                {
                    "category": "clarify_existing_qualification",
                    "priority": "high" if m.priority == "required" else "medium",
                    "title": f"Clarify your relevant evidence for '{m.description}'",
                    "rationale": m.explanation,
                    "requirement_id": m.requirement_id,
                }
            )
        elif m.classification == "not_evidenced" and m.priority == "required":
            opportunities.append(
                {
                    "category": "develop_missing_skill",
                    "priority": "medium",
                    "title": f"Skill development or factual check: '{m.description}'",
                    "rationale": (
                        "Not evidenced in your confirmed profile. Only add if you genuinely have "
                        "supporting experience; otherwise treat as a learning target."
                    ),
                    "requirement_id": m.requirement_id,
                }
            )

    for kw in kw_meta.get("supported_but_absent", []):
        opportunities.append(
            {
                "category": "add_supported_keyword",
                "priority": "medium",
                "title": f"Include supported keyword '{kw}' in your resume text",
                "rationale": "Confirmed in your candidate profile but absent from resume phrasing.",
                "requirement_id": None,
            }
        )

    return {
        "scoring_version": SCORING_VERSION,
        "overall_score": overall_score,
        "interpretation": interpretation,
        "default_weights": DEFAULT_WEIGHTS,
        "effective_weights": effective_weights,
        "component_scores": raw_components,
        "component_details": {
            "skills": skills_meta,
            "experience": exp_meta,
            "keywords": kw_meta,
            "ats_readability": ats_meta,
        },
        "assessment_coverage": {
            "assessed_components": [k for k, v in raw_components.items() if v is not None],
            "not_assessable_components": not_assessable,
            "total_requirements": len(matches),
        },
        "gap_analysis": gap_analysis,
        "improvement_opportunities": opportunities,
    }
