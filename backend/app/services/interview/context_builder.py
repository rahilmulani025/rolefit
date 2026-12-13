import hashlib
import json
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.schemas.candidate_profile import CandidateProfileData
from app.ai.schemas.interview import InterviewConfiguration
from app.ai.schemas.job_analysis import JobRequirementsData
from app.core.errors import ApiError
from app.repositories import analyses as analysis_repo
from app.repositories import candidate_profiles as cp_repo
from app.repositories import optimizations as opt_repo


def _minimize_candidate_profile(profile: CandidateProfileData) -> dict:
    """Return privacy-minimized candidate facts without contact PII."""
    return {
        "professional_summary": profile.professional_summary,
        "technical_skills": [
            {"name": s.name, "category": s.category, "origin": s.origin}
            for s in profile.technical_skills[:50]
        ],
        "soft_skills": list(profile.soft_skills[:20]),
        "work_experience": [
            {
                "job_title": e.job_title,
                "organization": e.organization,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "responsibilities": e.responsibilities[:6],
                "technologies": e.technologies[:15],
                "origin": e.origin,
            }
            for e in profile.work_experience[:10]
        ],
        "internships": [
            {
                "job_title": e.job_title,
                "organization": e.organization,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "responsibilities": e.responsibilities[:5],
                "technologies": e.technologies[:15],
                "origin": e.origin,
            }
            for e in profile.internships[:6]
        ],
        "projects": [
            {
                "title": p.title,
                "description": p.description,
                "technologies": p.technologies[:15],
                "responsibilities": p.responsibilities[:5],
                "outcomes": p.outcomes[:5],
                "origin": p.origin,
            }
            for p in profile.projects[:10]
        ],
        "education": [
            {
                "institution": ed.institution,
                "degree": ed.degree,
                "specialization": ed.specialization,
            }
            for ed in profile.education[:5]
        ],
        "certifications": [
            {"name": c.name, "issuer": c.issuer} for c in profile.certifications[:10]
        ],
        "achievements": list(profile.achievements[:10]),
    }


def build_interview_context_snapshot(
    session: Session,
    *,
    user_id: UUID,
    config: InterviewConfiguration,
) -> tuple[dict, str, str | None, UUID | None, UUID | None, UUID | None, str]:
    """Resolve owned context and return snapshot tuple + fingerprint."""
    candidate_profile_id: UUID | None = config.candidate_profile_id
    analysis_id: UUID | None = config.analysis_id
    resume_version_id: UUID | None = config.resume_version_id

    if config.context_type == "job_analysis":
        assert config.analysis_id is not None
        bundle = analysis_repo.get_analysis_bundle(session, user_id, config.analysis_id)
        if bundle is None:
            raise ApiError(404, "analysis_not_found", "Selected job analysis was not found.")
        analysis, target_job, job_req_record, resume = bundle
        profile_row = cp_repo.get_candidate_profile_by_resume(session, user_id, resume.id)
        candidate_profile_id = analysis.candidate_profile_id
        profile_data = CandidateProfileData.model_validate(analysis.candidate_profile_snapshot)
        req_data = JobRequirementsData.model_validate(job_req_record.requirements_data)

        focus_topics = [s.name for s in profile_data.technical_skills[:12]]
        gap_topics = [
            item.get("description", "")
            for item in (analysis.gap_analysis or {}).get("not_evidenced", [])[:8]
            if item.get("description")
        ]
        snapshot = {
            "context_type": "job_analysis",
            "target_role": target_job.role_title,
            "company": target_job.company_name,
            "candidate_profile": _minimize_candidate_profile(profile_data),
            "candidate_profile_review_status": profile_row.review_status
            if profile_row
            else "confirmed",
            "job_requirements": {
                "required_technical_skills": [
                    {"id": r.id, "description": r.description}
                    for r in req_data.required_technical_skills[:20]
                ],
                "preferred_technical_skills": [
                    {"id": r.id, "description": r.description}
                    for r in req_data.preferred_technical_skills[:15]
                ],
                "responsibilities": [
                    {"id": r.id, "description": r.description}
                    for r in req_data.responsibilities[:10]
                ],
            },
            "gap_summary": {
                "matched": [
                    m.get("description")
                    for m in (analysis.gap_analysis or {}).get("matched", [])[:15]
                ],
                "underrepresented": [
                    m.get("description")
                    for m in (analysis.gap_analysis or {}).get("underrepresented", [])[:10]
                ],
                "not_evidenced": gap_topics,
            },
            "focus_topics": focus_topics,
            "gap_topics": gap_topics,
        }
        target_role = target_job.role_title
        company = target_job.company_name
    elif config.context_type == "resume_profile":
        assert config.candidate_profile_id is not None
        profile_row = cp_repo.get_candidate_profile_by_id(
            session, user_id, config.candidate_profile_id
        )
        if profile_row is None:
            raise ApiError(
                404, "candidate_profile_not_found", "Selected candidate profile was not found."
            )
        profile_data = CandidateProfileData.model_validate(profile_row.profile_data)
        target_role = (config.target_role or "").strip() or (
            profile_data.work_experience[0].job_title
            if profile_data.work_experience
            else "Software & Technical Role"
        )
        company = config.company
        focus_topics = [s.name for s in profile_data.technical_skills[:12]]
        snapshot = {
            "context_type": "resume_profile",
            "target_role": target_role,
            "company": company,
            "job_description_excerpt": (config.job_description or "")[:3000] or None,
            "candidate_profile": _minimize_candidate_profile(profile_data),
            "candidate_profile_review_status": profile_row.review_status,
            "focus_topics": focus_topics,
            "gap_topics": [],
        }
    else:
        # role_only
        target_role = (config.target_role or "").strip()
        company = config.company
        if config.interview_type == "project_based" or config.interview_type == "resume_based":
            raise ApiError(
                422,
                "interview_context_missing",
                f"Interview type '{config.interview_type}' requires a candidate profile "
                "or job analysis.",
            )
        snapshot = {
            "context_type": "role_only",
            "target_role": target_role,
            "company": company,
            "job_description_excerpt": (config.job_description or "")[:4000] or None,
            "candidate_profile": None,
            "focus_topics": [target_role],
            "gap_topics": [],
        }

    if config.focus_topic and config.focus_topic.strip():
        ft = config.focus_topic.strip()[:200]
        snapshot["focus_topic"] = ft
        existing_topics = [t for t in snapshot.get("focus_topics", []) if t.lower() != ft.lower()]
        snapshot["focus_topics"] = [ft, *existing_topics]

    if resume_version_id is not None:
        rv = opt_repo.get_resume_version_for_user(session, user_id, resume_version_id)
        if rv is None:
            raise ApiError(
                404, "resume_version_not_found", "Selected resume version was not found."
            )
        snapshot["resume_version_id"] = str(resume_version_id)

    fingerprint = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    return (
        snapshot,
        target_role,
        company,
        candidate_profile_id,
        analysis_id,
        resume_version_id,
        fingerprint,
    )
