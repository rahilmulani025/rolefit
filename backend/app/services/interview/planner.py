from dataclasses import dataclass

from app.ai.schemas.interview import (
    ContextType,
    DifficultyLevel,
    InterviewType,
    QuestionCategory,
)


@dataclass(frozen=True)
class InterviewPlan:
    context_type: ContextType
    interview_type: InterviewType
    requested_difficulty: DifficultyLevel
    starting_difficulty: str
    primary_question_count: int
    estimated_duration_minutes: int
    category_allocation: dict[QuestionCategory, int]
    focus_topics: list[str]
    gap_topics: list[str]
    has_projects: bool
    has_candidate_profile: bool

    def to_dict(self) -> dict:
        return {
            "context_type": self.context_type,
            "interview_type": self.interview_type,
            "requested_difficulty": self.requested_difficulty,
            "starting_difficulty": self.starting_difficulty,
            "primary_question_count": self.primary_question_count,
            "estimated_duration_minutes": self.estimated_duration_minutes,
            "category_allocation": dict(self.category_allocation),
            "focus_topics": list(self.focus_topics),
            "gap_topics": list(self.gap_topics),
            "has_projects": self.has_projects,
            "has_candidate_profile": self.has_candidate_profile,
        }


def _allocate_mixed(
    *,
    total: int,
    has_projects: bool,
    has_candidate_profile: bool,
    has_gaps: bool,
) -> dict[QuestionCategory, int]:
    # Base proportions for 10 questions: 4 technical, 2 project/resume, 2 behavioral, 2 role/gap
    tech = round(total * 0.4)
    proj_or_res = round(total * 0.2) if has_candidate_profile else 0
    behav = round(total * 0.2)
    role_or_gap = total - (tech + proj_or_res + behav)

    alloc: dict[QuestionCategory, int] = {}
    if tech > 0:
        alloc["technical"] = tech
    if proj_or_res > 0:
        key: QuestionCategory = "project_based" if has_projects else "resume_based"
        alloc[key] = proj_or_res
    if behav > 0:
        alloc["behavioral"] = behav
    if role_or_gap > 0:
        if has_gaps and role_or_gap >= 2:
            alloc["role_specific"] = role_or_gap - 1
            alloc["gap_clarification"] = 1
        else:
            alloc["role_specific"] = role_or_gap
    return alloc


def build_interview_plan(
    *,
    context_type: ContextType,
    interview_type: InterviewType,
    difficulty: DifficultyLevel,
    primary_question_count: int,
    has_projects: bool,
    has_candidate_profile: bool,
    focus_topics: list[str],
    gap_topics: list[str],
) -> InterviewPlan:
    starting_difficulty = "intermediate" if difficulty == "adaptive" else difficulty

    if interview_type == "mixed":
        allocation = _allocate_mixed(
            total=primary_question_count,
            has_projects=has_projects,
            has_candidate_profile=has_candidate_profile,
            has_gaps=bool(gap_topics),
        )
    elif interview_type == "project_based":
        if has_projects:
            allocation = {"project_based": primary_question_count}
        elif has_candidate_profile:
            allocation = {"resume_based": primary_question_count}
        else:
            allocation = {"role_specific": primary_question_count}
    elif interview_type == "resume_based":
        if has_candidate_profile:
            allocation = {"resume_based": primary_question_count}
        else:
            allocation = {"role_specific": primary_question_count}
    else:
        allocation = {interview_type: primary_question_count}

    # Guarantee exact sum == primary_question_count
    current_sum = sum(allocation.values())
    if current_sum != primary_question_count:
        first_key = next(iter(allocation))
        allocation[first_key] = max(
            1, allocation[first_key] + (primary_question_count - current_sum)
        )

    return InterviewPlan(
        context_type=context_type,
        interview_type=interview_type,
        requested_difficulty=difficulty,
        starting_difficulty=starting_difficulty,
        primary_question_count=primary_question_count,
        estimated_duration_minutes=primary_question_count * 3,
        category_allocation=allocation,
        focus_topics=focus_topics[:15],
        gap_topics=gap_topics[:10],
        has_projects=has_projects,
        has_candidate_profile=has_candidate_profile,
    )
