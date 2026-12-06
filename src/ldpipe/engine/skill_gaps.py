"""Derive explainable learning gaps from gated, point-in-time Silver evidence."""
from __future__ import annotations

from typing import Any


def derive_skill_gaps(employee: dict[str, Any]) -> list[dict[str, Any]]:
    """Return skill gaps and their supporting source references for one journey.

    Onboarding compares observed/current skills and interview ratings with the
    JD competency requirements. Promotion compares the latest appraisal with
    the target-role matrix. PoC compares the assignment stack with observed
    current-stack skills. This function only reads the already gated Silver row.
    """
    journey = employee.get("journey")
    sources = employee.get("source_files") or []
    evidence = employee.get("skill_evidence") or []

    def source_refs(*types: str) -> list[dict[str, str]]:
        return [
            {"source_type": item["source_type"], "path": item["path"]}
            for item in sources
            if item.get("source_type") in types
        ]

    by_skill: dict[str, list[dict[str, Any]]] = {}
    for item in evidence:
        by_skill.setdefault(str(item.get("skill", "")), []).append(item)

    gaps: list[dict[str, Any]] = []
    if journey == "onboarding":
        targets = dict(employee.get("competency_matrix") or {})
        targets.update(employee.get("required_skills") or {})
        ratings = employee.get("skill_ratings") or {}
        observed = set(employee.get("observed_skills") or [])
        improvements = {item.get("skill") for item in employee.get("improvement_areas") or []}
        for skill, target in sorted(targets.items()):
            if target is None:
                continue
            # A resume mention is exposure evidence, not a proficiency rating.
            values = [float(value) for value in (ratings.get(skill),) if value is not None]
            level = max(values) if values else None
            if skill in improvements and (level is None or level < float(target)):
                reason = "Interview feedback identified this as an improvement area."
                refs = source_refs("interview_feedback", "target_job_description")
            elif level is not None and level < float(target):
                reason = f"Observed level {level:g} is below the role target {float(target):g}."
                refs = source_refs("resume", "interview_feedback", "target_job_description")
            elif level is None and skill not in observed:
                reason = "Current evidence does not yet show this target skill."
                refs = source_refs("resume", "interview_feedback", "target_job_description")
            elif level is None:
                reason = "Mentioned in work history, but proficiency has not been assessed."
                refs = source_refs("resume", "interview_feedback", "target_job_description")
            else:
                continue
            gaps.append({"skill": skill, "current_level": level, "target_level": float(target), "reason": reason, "sources": refs, "evidence": by_skill.get(skill, [])})

    elif journey == "promotion":
        current = employee.get("current_levels") or {}
        target = employee.get("target_levels") or {}
        for skill, target_level in sorted(target.items()):
            current_level = current.get(skill)
            if current_level is None or float(current_level) < float(target_level):
                gaps.append({
                    "skill": skill,
                    "current_level": None if current_level is None else float(current_level),
                    "target_level": float(target_level),
                    "reason": "Latest appraisal is below the target-role competency level." if current_level is not None else "No current appraisal evidence is available for this target competency.",
                    "sources": source_refs("appraisal", "feedback_360", "target_job_description"),
                    "evidence": by_skill.get(skill, []),
                })

    elif journey == "poc":
        current = set(employee.get("current_stack") or [])
        for skill in sorted(set(employee.get("target_stack") or []) - current):
            gaps.append({
                "skill": skill,
                "current_level": None,
                "target_level": None,
                "reason": "Required by the assignment brief and not present in the current stack.",
                "sources": source_refs("resume", "poc_brief"),
                "evidence": by_skill.get(skill, []),
            })
    else:
        raise ValueError(f"Unsupported journey for skill-gap derivation: {journey}")

    return gaps
