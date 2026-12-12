import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.ai.exceptions import AIProviderError
from app.ai.prompts.candidate_job_matching_v1 import PROMPT_VERSION as MATCHING_PROMPT_VERSION
from app.ai.prompts.candidate_job_matching_v1 import (
    SYSTEM_INSTRUCTIONS as MATCHING_SYSTEM_INSTRUCTIONS,
)
from app.ai.prompts.candidate_job_matching_v1 import build_user_prompt as build_matching_user_prompt
from app.ai.providers.base import AIUsageMetadata, StructuredGenerationRequest
from app.ai.schemas.candidate_profile import CandidateProfileData
from app.ai.schemas.job_analysis import (
    CandidateMatchEvidence,
    ExtractedRequirement,
    JobRequirementsData,
    RequirementMatchResult,
    SemanticMatchBatch,
)
from app.ai.service import AIService
from app.core.settings import Settings
from app.services.skill_normalizer import (
    is_protected_distinct,
    normalize_skill_token,
    skill_aliases_for,
    term_in_text,
)

_WS_RE = re.compile(r"\s+")


def _collapse(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


@dataclass(frozen=True)
class CandidateSkillItem:
    raw: str
    normalized: str
    evidence: CandidateMatchEvidence


def _collect_candidate_items(
    profile: CandidateProfileData,
) -> tuple[list[CandidateSkillItem], str]:
    items: list[CandidateSkillItem] = []
    corpus_parts: list[str] = []

    if profile.professional_summary:
        corpus_parts.append(profile.professional_summary)

    for sk in profile.technical_skills:
        items.append(
            CandidateSkillItem(
                raw=sk.name,
                normalized=normalize_skill_token(sk.name),
                evidence=CandidateMatchEvidence(
                    source_type="skill",
                    label=sk.name,
                    excerpt=sk.evidence_references[0].source_excerpt
                    if sk.evidence_references
                    else sk.name,
                ),
            )
        )
        corpus_parts.append(sk.name)

    for soft in profile.soft_skills:
        items.append(
            CandidateSkillItem(
                raw=soft,
                normalized=normalize_skill_token(soft),
                evidence=CandidateMatchEvidence(source_type="skill", label=soft, excerpt=soft),
            )
        )
        corpus_parts.append(soft)

    for exp_list, stype in (
        (profile.work_experience, "work_experience"),
        (profile.internships, "internship"),
    ):
        for exp in exp_list:
            label = f"{exp.job_title} at {exp.organization}"
            corpus_parts.extend([exp.organization, exp.job_title, exp.description or ""])
            corpus_parts.extend(exp.responsibilities)
            corpus_parts.extend(exp.achievements)
            for tech in exp.technologies:
                items.append(
                    CandidateSkillItem(
                        raw=tech,
                        normalized=normalize_skill_token(tech),
                        evidence=CandidateMatchEvidence(
                            source_type=stype, label=label, excerpt=tech
                        ),
                    )
                )
                corpus_parts.append(tech)

    for proj in profile.projects:
        corpus_parts.extend(
            [proj.title, proj.description or "", *proj.responsibilities, *proj.outcomes]
        )
        for tech in proj.technologies:
            items.append(
                CandidateSkillItem(
                    raw=tech,
                    normalized=normalize_skill_token(tech),
                    evidence=CandidateMatchEvidence(
                        source_type="project", label=proj.title, excerpt=tech
                    ),
                )
            )
            corpus_parts.append(tech)

    for edu in profile.education:
        corpus_parts.extend([edu.institution, edu.degree or "", edu.specialization or ""])
    for cert in profile.certifications:
        items.append(
            CandidateSkillItem(
                raw=cert.name,
                normalized=normalize_skill_token(cert.name),
                evidence=CandidateMatchEvidence(
                    source_type="certification", label=cert.name, excerpt=cert.name
                ),
            )
        )
        corpus_parts.append(cert.name)

    corpus_parts.extend(profile.achievements)
    corpus_parts.extend(profile.publications)
    corpus_parts.extend(profile.languages)
    corpus_parts.extend(profile.additional_information)

    return items, "\n".join(p for p in corpus_parts if p)


def _match_deterministic_term(
    term: str,
    candidate_items: list[CandidateSkillItem],
    profile_corpus: str,
    normalized_resume_text: str,
) -> tuple[str, str, list[CandidateMatchEvidence]] | None:
    """Return (classification, method, evidence) or None if unresolved."""
    term_norm = normalize_skill_token(term)
    raw_lower = term.strip().lower()

    # Stage 1a: Exact match in candidate items
    exact_ev = [it.evidence for it in candidate_items if it.raw.strip().lower() == raw_lower]
    if exact_ev:
        in_resume = any(
            term_in_text(alias, normalized_resume_text) for alias in skill_aliases_for(term)
        )
        classification = "matched" if in_resume else "underrepresented"
        return classification, "exact", exact_ev[:3]

    # Stage 1b: Normalized alias match
    alias_ev = [it.evidence for it in candidate_items if it.normalized == term_norm]
    if alias_ev:
        in_resume = any(
            term_in_text(alias, normalized_resume_text) for alias in skill_aliases_for(term)
        )
        classification = "matched" if in_resume else "underrepresented"
        return classification, "alias", alias_ev[:3]

    # Stage 1c: Token-boundary match in confirmed profile corpus or normalized resume
    for alias in skill_aliases_for(term):
        if term_in_text(alias, profile_corpus):
            return (
                "matched" if term_in_text(alias, normalized_resume_text) else "underrepresented",
                "exact" if alias == raw_lower else "alias",
                [
                    CandidateMatchEvidence(
                        source_type="resume_text", label="Confirmed profile", excerpt=term
                    )
                ],
            )
        if term_in_text(alias, normalized_resume_text):
            return (
                "underrepresented",
                "exact" if alias == raw_lower else "alias",
                [
                    CandidateMatchEvidence(
                        source_type="resume_text", label="Resume text", excerpt=term
                    )
                ],
            )

    # Stage 2: Conservative fuzzy match (>= 0.90 on tokens >= 4 chars, respecting distinct tech)
    if len(term_norm) >= 4:
        for it in candidate_items:
            if len(it.normalized) < 4 or is_protected_distinct(term, it.raw):
                continue
            ratio = SequenceMatcher(None, term_norm, it.normalized).ratio()
            if ratio >= 0.90:
                return ("matched", "fuzzy", [it.evidence])

    return None


def _minimize_profile_for_ai(profile: CandidateProfileData) -> dict:
    return {
        "professional_summary": profile.professional_summary,
        "technical_skills": [s.name for s in profile.technical_skills],
        "soft_skills": profile.soft_skills,
        "education": [
            {"institution": e.institution, "degree": e.degree, "specialization": e.specialization}
            for e in profile.education
        ],
        "work_experience": [
            {
                "organization": w.organization,
                "job_title": w.job_title,
                "responsibilities": w.responsibilities[:6],
                "technologies": w.technologies,
            }
            for w in profile.work_experience
        ],
        "internships": [
            {
                "organization": i.organization,
                "job_title": i.job_title,
                "responsibilities": i.responsibilities[:6],
                "technologies": i.technologies,
            }
            for i in profile.internships
        ],
        "projects": [
            {
                "title": p.title,
                "description": p.description,
                "technologies": p.technologies,
            }
            for p in profile.projects
        ],
        "certifications": [c.name for c in profile.certifications],
    }


def run_hybrid_matching(
    *,
    profile: CandidateProfileData,
    normalized_resume_text: str,
    requirements: JobRequirementsData,
    settings: Settings,
    use_ai_semantic: bool = True,
) -> tuple[list[RequirementMatchResult], AIUsageMetadata | None, int]:
    """Match confirmed candidate profile against grounded job requirements."""
    candidate_items, profile_corpus = _collect_candidate_items(profile)
    collapsed_grounding = _collapse(profile_corpus + "\n" + normalized_resume_text)

    all_reqs: list[ExtractedRequirement] = [
        *[
            r.model_copy(update={"category": "technical_skill", "priority": "required"})
            for r in requirements.required_technical_skills
        ],
        *[
            r.model_copy(update={"category": "technical_skill", "priority": "preferred"})
            for r in requirements.preferred_technical_skills
        ],
        *[
            r.model_copy(update={"category": "soft_skill", "priority": "required"})
            for r in requirements.required_soft_skills
        ],
        *[
            r.model_copy(update={"category": "soft_skill", "priority": "preferred"})
            for r in requirements.preferred_soft_skills
        ],
        *[
            r.model_copy(update={"category": "experience"})
            for r in requirements.experience_requirements
        ],
        *[
            r.model_copy(update={"category": "education"})
            for r in requirements.education_requirements
        ],
        *[r.model_copy(update={"category": "certification"}) for r in requirements.certifications],
        *[
            r.model_copy(update={"category": "domain_knowledge"})
            for r in requirements.domain_knowledge
        ],
    ]

    results_by_id: dict[str, RequirementMatchResult] = {}
    unresolved: list[ExtractedRequirement] = []

    for req in all_reqs:
        terms_to_try = [req.description, *req.alternatives]
        best_match: tuple[str, str, list[CandidateMatchEvidence]] | None = None
        for term in terms_to_try:
            m = _match_deterministic_term(
                term, candidate_items, profile_corpus, normalized_resume_text
            )
            if m is not None:
                best_match = m
                if m[0] == "matched":
                    break

        if best_match is not None:
            classification, method, evidence = best_match
            results_by_id[req.id] = RequirementMatchResult(
                requirement_id=req.id,
                description=req.description,
                category=req.category,
                priority=req.priority,
                classification=classification,  # type: ignore[arg-type]
                matching_method=method,  # type: ignore[arg-type]
                explanation=(
                    "Matched directly in confirmed candidate profile and resume."
                    if classification == "matched"
                    else "Supported in candidate records but underrepresented in resume emphasis."
                ),
                candidate_evidence=evidence,
                job_evidence=req.evidence,
            )
        else:
            unresolved.append(req)

    # Stage 3: Bounded AI semantic matching only for unresolved requirements (max 25).
    ai_usage: AIUsageMetadata | None = None
    ai_retries = 0
    if use_ai_semantic and unresolved:
        batch_reqs = [
            {
                "requirement_id": r.id,
                "description": r.description,
                "category": r.category,
                "alternatives": r.alternatives,
            }
            for r in unresolved[:25]
        ]
        minimized = _minimize_profile_for_ai(profile)
        req = StructuredGenerationRequest(
            system_instructions=MATCHING_SYSTEM_INSTRUCTIONS,
            user_prompt=build_matching_user_prompt(minimized, batch_reqs),
            response_schema=SemanticMatchBatch,
            schema_name="SemanticMatchBatch",
            temperature=0.0,
            max_output_tokens=min(settings.ai_max_output_tokens, 2500),
            timeout_seconds=float(settings.ai_timeout_seconds),
        )
        try:
            outcome = AIService(settings).generate_structured(req, allow_fallback=False)
            ai_usage = outcome.result.usage
            ai_retries = outcome.retry_count
            batch = SemanticMatchBatch.model_validate(outcome.result.parsed)
            req_lookup = {r.id: r for r in unresolved}

            for dec in batch.decisions:
                target_req = req_lookup.get(dec.requirement_id)
                if target_req is None or dec.requirement_id in results_by_id:
                    continue

                # Stage 4: Validate AI-cited evidence excerpts against candidate corpus.
                valid_excerpts = [
                    ex for ex in dec.evidence_excerpts if _collapse(ex) in collapsed_grounding
                ]
                classification = dec.classification
                review_warning: str | None = None
                if (
                    classification in {"matched", "partial_match", "underrepresented"}
                    and not valid_excerpts
                ):
                    classification = "not_evidenced"
                    review_warning = (
                        "Semantic match lacked verifiable candidate evidence and was downgraded."
                    )

                results_by_id[target_req.id] = RequirementMatchResult(
                    requirement_id=target_req.id,
                    description=target_req.description,
                    category=target_req.category,
                    priority=target_req.priority,
                    classification=classification,
                    matching_method="semantic_ai",
                    explanation=dec.explanation,
                    candidate_evidence=[
                        CandidateMatchEvidence(
                            source_type="resume_text",
                            label="Confirmed profile evidence",
                            excerpt=ex,
                        )
                        for ex in valid_excerpts[:3]
                    ],
                    job_evidence=target_req.evidence,
                    review_warning=review_warning,
                )
        except AIProviderError:
            # Degrade gracefully to deterministic not_evidenced if semantic step fails.
            pass

    # Fill any remaining unresolved items deterministically as not_evidenced.
    for req in unresolved:
        if req.id not in results_by_id:
            results_by_id[req.id] = RequirementMatchResult(
                requirement_id=req.id,
                description=req.description,
                category=req.category,
                priority=req.priority,
                classification="not_evidenced",
                matching_method="rule_based",
                explanation="No supporting evidence found in confirmed profile or resume.",
                candidate_evidence=[],
                job_evidence=req.evidence,
            )

    ordered = [results_by_id[r.id] for r in all_reqs if r.id in results_by_id]
    return ordered, ai_usage, ai_retries


__all__ = ["MATCHING_PROMPT_VERSION", "run_hybrid_matching"]
