from dataclasses import dataclass

from app.ai.schemas.evaluation import RUBRIC_VERSION


@dataclass(frozen=True)
class RubricCriterion:
    criterion_id: str
    label: str
    weight: int  # integer percentage summing to 100
    description: str


@dataclass(frozen=True)
class EvaluationRubric:
    rubric_id: str
    rubric_version: str
    category: str
    criteria: tuple[RubricCriterion, ...]


SCORING_ANCHORS: dict[int, str] = {
    0: "No demonstrated criterion satisfaction.",
    25: "Limited or substantially incorrect.",
    50: "Partially demonstrated.",
    75: "Mostly demonstrated.",
    100: "Fully demonstrated for the question's scope.",
}

RUBRIC_REGISTRY: dict[str, EvaluationRubric] = {
    "technical": EvaluationRubric(
        rubric_id="technical_v1",
        rubric_version=RUBRIC_VERSION,
        category="technical",
        criteria=(
            RubricCriterion(
                "technical_accuracy",
                "Technical accuracy",
                35,
                "Correctness of technical concepts, terminology, and behavior.",
            ),
            RubricCriterion(
                "completeness",
                "Completeness",
                25,
                "Covers key aspects expected for the question's difficulty and scope.",
            ),
            RubricCriterion(
                "relevance",
                "Relevance",
                20,
                "Directly addresses what the question asked without off-topic filler.",
            ),
            RubricCriterion(
                "clarity_and_structure",
                "Clarity and structure",
                15,
                "Clear, logical explanation that is easy to follow.",
            ),
            RubricCriterion(
                "practical_reasoning",
                "Practical reasoning",
                5,
                "Applies sound trade-offs or real-world engineering judgment.",
            ),
        ),
    ),
    "behavioral": EvaluationRubric(
        rubric_id="behavioral_v1",
        rubric_version=RUBRIC_VERSION,
        category="behavioral",
        criteria=(
            RubricCriterion(
                "relevance",
                "Relevance",
                25,
                "Directly addresses the behavioral prompt and target role context.",
            ),
            RubricCriterion(
                "situation_and_task",
                "Situation and task",
                15,
                "Establishes clear context, challenge, or hypothetical scenario.",
            ),
            RubricCriterion(
                "actions_and_ownership",
                "Actions and ownership",
                25,
                "Explains concrete personal actions, decisions, and reasoning.",
            ),
            RubricCriterion(
                "results_and_reflection",
                "Results and reflection",
                20,
                "Describes outcomes, learnings, or expected impact without inventing metrics.",
            ),
            RubricCriterion(
                "clarity_and_structure",
                "Clarity and structure",
                15,
                "Coherent narrative structure (STAR or valid equivalent).",
            ),
        ),
    ),
    "project_based": EvaluationRubric(
        rubric_id="project_based_v1",
        rubric_version=RUBRIC_VERSION,
        category="project_based",
        criteria=(
            RubricCriterion(
                "technical_understanding",
                "Technical understanding",
                30,
                "Demonstrates sound understanding of technologies used in the project.",
            ),
            RubricCriterion(
                "implementation_knowledge",
                "Implementation knowledge",
                25,
                "Explains concrete implementation details grounded in the candidate's project.",
            ),
            RubricCriterion(
                "problem_solving",
                "Problem-solving",
                20,
                "Shows how technical challenges or edge cases were diagnosed and resolved.",
            ),
            RubricCriterion(
                "design_decisions",
                "Design decisions",
                15,
                "Articulates architectural choices and alternatives considered.",
            ),
            RubricCriterion(
                "clarity_and_structure",
                "Clarity",
                10,
                "Communicates project context and details clearly.",
            ),
        ),
    ),
    "role_specific": EvaluationRubric(
        rubric_id="role_specific_v1",
        rubric_version=RUBRIC_VERSION,
        category="role_specific",
        criteria=(
            RubricCriterion(
                "role_understanding",
                "Role understanding",
                25,
                "Shows awareness of the target role's responsibilities and constraints.",
            ),
            RubricCriterion(
                "practical_application",
                "Practical application",
                30,
                "Applies relevant skills or realistic workflows to the role scenario.",
            ),
            RubricCriterion(
                "reasoning",
                "Reasoning",
                20,
                "Provides sound justification for proposed approaches.",
            ),
            RubricCriterion(
                "completeness",
                "Completeness",
                15,
                "Addresses the main dimensions of the scenario.",
            ),
            RubricCriterion(
                "clarity_and_structure",
                "Clarity",
                10,
                "Presents ideas clearly and concisely.",
            ),
        ),
    ),
    "resume_based": EvaluationRubric(
        rubric_id="resume_based_v1",
        rubric_version=RUBRIC_VERSION,
        category="resume_based",
        criteria=(
            RubricCriterion(
                "experience_grounding",
                "Experience grounding",
                30,
                "Connects answer clearly to confirmed resume background without fabrication.",
            ),
            RubricCriterion(
                "technical_depth",
                "Technical depth",
                25,
                "Explains the tools, workflows, or decisions involved at appropriate depth.",
            ),
            RubricCriterion(
                "relevance",
                "Relevance",
                20,
                "Directly answers the question asked.",
            ),
            RubricCriterion(
                "problem_solving",
                "Problem-solving",
                15,
                "Demonstrates troubleshooting, adaptation, or lessons learned.",
            ),
            RubricCriterion(
                "clarity_and_structure",
                "Clarity",
                10,
                "Well-structured, concise communication.",
            ),
        ),
    ),
    "gap_clarification": EvaluationRubric(
        rubric_id="gap_clarification_v1",
        rubric_version=RUBRIC_VERSION,
        category="gap_clarification",
        criteria=(
            RubricCriterion(
                "self_awareness_and_honesty",
                "Self-awareness and honesty",
                30,
                "Honestly distinguishes existing familiarity from areas still to learn.",
            ),
            RubricCriterion(
                "foundational_understanding",
                "Foundational understanding",
                25,
                "Demonstrates conceptual grasp or transferable fundamentals.",
            ),
            RubricCriterion(
                "learning_approach",
                "Learning approach",
                25,
                "Articulates practical steps to ramp up or apply related skills.",
            ),
            RubricCriterion(
                "relevance",
                "Relevance",
                10,
                "Addresses the target requirement directly.",
            ),
            RubricCriterion(
                "clarity_and_structure",
                "Clarity",
                10,
                "Clear, constructive communication.",
            ),
        ),
    ),
}


def get_rubric_for_category(category: str) -> EvaluationRubric:
    return RUBRIC_REGISTRY.get(category, RUBRIC_REGISTRY["role_specific"])
