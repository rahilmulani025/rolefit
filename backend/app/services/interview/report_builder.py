from collections import defaultdict


def build_deterministic_report_synthesis(
    *,
    session_items: list[dict],
    evaluations_by_qid: dict[str, dict],
    metrics: dict,
) -> dict:
    """Aggregate strengths, improvement areas, limitations, and prioritized prep plan."""
    strengths: list[str] = []
    improvement_areas: list[str] = []
    limitations: list[str] = [
        "AI-assisted practice feedback is educational and not a validated psychometric "
        "or hiring score.",
    ]

    incorrect_topics: dict[str, set[str]] = defaultdict(set)
    missing_topics: dict[str, set[str]] = defaultdict(set)
    study_topic_qids: dict[str, set[str]] = defaultdict(set)

    evaluated_count = 0
    for item in session_items:
        qid = str(item["question_id"])
        ev = evaluations_by_qid.get(qid)
        if not ev or ev.get("status") != "completed":
            continue
        evaluated_count += 1
        strengths.extend(ev.get("strengths", []))
        improvement_areas.extend(ev.get("improvement_areas", []))
        limitations.extend(ev.get("assessment_limitations", []))

        for concept in ev.get("concept_assessments", []):
            cname = str(concept.get("concept", "")).strip()
            cstatus = concept.get("status")
            if cname and cstatus == "incorrect":
                incorrect_topics[cname].add(qid)
            elif cname and cstatus == "missing":
                missing_topics[cname].add(qid)

        for topic in ev.get("study_topics", []):
            t = str(topic).strip()
            if t:
                study_topic_qids[t].add(qid)

    if evaluated_count == 0:
        limitations.append(
            "No submitted answers were evaluated (all questions were skipped or failed); "
            "answer quality is unavailable."
        )

    prep_plan: list[dict] = []
    seen_topics: set[str] = set()

    # Priority 1: Incorrect concepts demonstrated in submitted answers
    for concept, qids in incorrect_topics.items():
        key = concept.lower()
        if key in seen_topics:
            continue
        seen_topics.add(key)
        prep_plan.append(
            {
                "topic": concept,
                "priority": "high",
                "reason": "Concept was stated inaccurately in one or more submitted answers.",
                "related_question_ids": sorted(qids),
                "concepts_to_revise": [concept],
                "suggested_activity": (
                    f"Review core principles of {concept} and practice explaining "
                    "a concrete example."
                ),
                "estimated_study_minutes": 30,
            }
        )

    # Priority 2: Repeated or missing concepts from evaluated answers
    for concept, qids in sorted(missing_topics.items(), key=lambda kv: -len(kv[1])):
        key = concept.lower()
        if key in seen_topics or len(prep_plan) >= 8:
            continue
        seen_topics.add(key)
        prep_plan.append(
            {
                "topic": concept,
                "priority": "high" if len(qids) > 1 else "medium",
                "reason": "Important concept omitted from submitted answer(s).",
                "related_question_ids": sorted(qids),
                "concepts_to_revise": [concept],
                "suggested_activity": (
                    f"Write a concise 3-bullet summary covering {concept} and test yourself "
                    "in a targeted mock interview."
                ),
                "estimated_study_minutes": 20,
            }
        )

    # Priority 3: Remaining study topics surfaced by evaluator
    for topic, qids in sorted(study_topic_qids.items(), key=lambda kv: -len(kv[1])):
        key = topic.lower()
        if key in seen_topics or len(prep_plan) >= 10:
            continue
        seen_topics.add(key)
        prep_plan.append(
            {
                "topic": topic,
                "priority": "medium",
                "reason": "Recommended follow-up topic from evaluated responses.",
                "related_question_ids": sorted(qids),
                "concepts_to_revise": [topic],
                "suggested_activity": (
                    f"Practice a short explanation and edge-case walkthrough for {topic}."
                ),
                "estimated_study_minutes": 15,
            }
        )

    return {
        "strengths": list(dict.fromkeys(s.strip() for s in strengths if s and s.strip()))[:10],
        "improvement_areas": list(
            dict.fromkeys(a.strip() for a in improvement_areas if a and a.strip())
        )[:10],
        "preparation_plan": prep_plan,
        "assessment_limitations": list(dict.fromkeys(limitations))[:8],
        "metrics": metrics,
    }
