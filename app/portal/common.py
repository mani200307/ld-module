"""Presentation helpers for the employee and manager Learning Hub."""
from __future__ import annotations

import csv
import re
from datetime import date
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from ldpipe.config import RAW
from ldpipe.quality.rbac import get_view


def directory() -> list[dict[str, str]]:
    """Read the synthetic roster used by the prototype's demo identities."""
    path = RAW / "profiles/employees.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def demo_employees() -> list[dict[str, str]]:
    """Return the three synthetic journey examples for the employee preview."""
    return [
        row for row in directory()
        if row.get("journey") in {"onboarding", "promotion", "poc"}
    ]


def employee_label(row: dict[str, str]) -> str:
    return f"{row.get('name', row['employee_id'])} · {row.get('team', 'L&D')}"


def status_label(status: str) -> str:
    return {
        "DRAFT": "Awaiting review",
        "APPROVED": "Ready to follow",
        "REJECTED": "Needs an update",
        "AT_RISK": "Schedule needs attention",
        "planned": "Planned",
        "in_progress": "In progress",
        "completed": "Completed",
    }.get(status, status.replace("_", " ").title())


def learning_reason(module: dict[str, Any]) -> str:
    """Translate internal plan rationale into a short employee-facing explanation."""
    raw = module.get("why", "")
    if "prerequisite for selected gap module" in raw.lower():
        return "This foundation comes first because a later step builds on it."
    match = re.search(r"Selected for (.*?)(?:;|$)", raw, flags=re.IGNORECASE)
    if match:
        goal = match.group(1).strip().rstrip(".")
        return f"Recommended to help you build confidence in {goal}."
    return "Chosen to support the development goals in this plan."


def render_timeline(plan: dict[str, Any], *, height_per_module: int = 30) -> None:
    """Display the plan's module dates in a compact timeline."""
    rows = [
        {
            "Learning step": f"{module['ordinal']}. {module['title']}",
            "Start": pd.to_datetime(module["start_date"]),
            "End": pd.to_datetime(module["end_date"]) + pd.Timedelta(value=1, unit="D"),
            "Status": status_label(module.get("status", "planned")),
        }
        for module in plan.get("modules", [])
    ]
    if not rows:
        st.info("Your learning steps will appear here when the plan is ready.")
        return
    chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(cornerRadius=5, height=18)
        .encode(
            x=alt.X("Start:T", title=None),
            x2="End:T",
            y=alt.Y("Learning step:N", sort=None, title=None),
            color=alt.Color("Status:N", title="Step status"),
            tooltip=["Learning step", "Start:T", "End:T", "Status"],
        )
        .properties(height=max(130, len(rows) * height_per_module), padding=10)
    )
    st.altair_chart(chart, width="stretch")


def render_learning_steps(plan: dict[str, Any]) -> None:
    """Show ordered learning steps and the evaluation rubric in employee language."""
    for module in plan.get("modules", []):
        with st.container(border=True):
            header, state = st.columns([5, 1])
            header.markdown(f"**{module['ordinal']:02d}  {module['title']}**")
            state.caption(status_label(module.get("status", "planned")))
            st.caption(
                f"{date.fromisoformat(module['start_date']):%b %-d} – "
                f"{date.fromisoformat(module['end_date']):%b %-d}  ·  "
                f"{module.get('duration_hours', module.get('hours', 0)):g} learning hours"
            )
            with st.expander("What you’ll practice and how it’s reviewed"):
                st.write(learning_reason(module))
                rubric = module.get("rubric", {})
                st.markdown(f"**Practice task**  \n{rubric.get('hands_on_task', 'A reviewer will share the task details.')}")
                criteria = rubric.get("criteria", [])
                if criteria:
                    st.markdown("**What your reviewer will look for**")
                    st.dataframe(criteria, hide_index=True, width="stretch")
                threshold = rubric.get("pass_threshold")
                if threshold is not None:
                    st.caption(
                        f"Target score: {threshold:.0%} · "
                        f"Reviewer: {rubric.get('reviewer_role', 'Manager')}"
                    )


def render_plan_basis(plan: dict[str, Any], role: str, actor_id: str, manager_id: str | None = None) -> None:
    """Show how gated evidence and target skills led to this module set."""
    employee_id = plan["employee_id"]
    profile = plan.get("profile_evidence", {})
    with st.expander("How this plan was built"):
        st.write("The pipeline reads the source records, applies the quality/privacy gate, derives skill focus areas, then matches those areas to the preloaded module catalogue and adds required prerequisites.")
        observed = profile.get("observed_skills", [])
        if role == "employee":
            st.markdown("**Skills mentioned in your work history**")
            st.write(", ".join(observed) if observed else "No resume skill mentions were available.")
            if observed:
                st.caption("A resume mention shows prior exposure; it is not a verified proficiency score.")
            st.markdown("**Development focus areas**")
            st.write(", ".join(plan.get("gaps", [])) or "No skill gaps were identified from the available records.")
        else:
            st.markdown("**Evidence-based skill assessment**")
            st.dataframe(
                [{"Focus skill": item.get("skill"), "Current evidence level": item.get("current_level"), "Target level": item.get("target_level"), "Reason": item.get("reason")} for item in plan.get("gap_basis", [])],
                hide_index=True,
                width="stretch",
            )

        st.markdown("**Source records**")
        class_by_source = {
            "interview_feedback": "interview_notes",
            "appraisal": "appraisals",
            "feedback_360": "appraisals",
            "schedule_feed": "calendar_details",
            "calendar_events": "calendar_details",
            "resume": "resumes",
            "target_job_description": "job_descriptions",
            "employee_roster": "employee_profile",
            "week1_notes": "documents",
            "poc_brief": "documents",
        }
        visible_sources = []
        hidden_count = 0
        for source in profile.get("source_files", []):
            view = get_view(
                role,
                [{"employee_id": employee_id, "source": source}],
                employee_id,
                data_class=class_by_source.get(source.get("source_type", ""), "documents"),
                actor_id=actor_id,
                manager_id=manager_id,
                employee_actor_id=employee_id if role == "employee" else None,
            )
            if view:
                item = source
                visible_sources.append({"Source": item.get("source_type", "record").replace("_", " ").title(), "File": item.get("path"), "Pipeline use": item.get("used_for"), "File hash": item.get("sha256", "")[:12] + "…"})
            else:
                hidden_count += 1
        if visible_sources:
            st.dataframe(visible_sources, hide_index=True, width="stretch")
        if hidden_count:
            st.caption(f"{hidden_count} source record(s) are hidden by your role’s access rules.")

        st.markdown("**How the modules match**")
        st.dataframe(
            [{"Order": module.get("ordinal"), "Module": module.get("title"), "Matched skill(s)": ", ".join(module.get("matched_skills", [])) or "Foundation required before a later module", "Plan reason": "Prerequisite" if module.get("added_prerequisite") else "Direct skill match"} for module in plan.get("modules", [])],
            hide_index=True,
            width="stretch",
        )
        versions = plan.get("versions", {})
        st.caption(f"Built as of {plan.get('as_of')} · dataset hash `{versions.get('dataset_hash', '—')[:16]}…` · scoring `{versions.get('scoring_version', '—')}` · registry `{versions.get('registry_version', '—')}")


def app_style() -> None:
    """Apply the Learning Hub visual language without changing Streamlit behavior."""
    st.markdown(
        """<style>
        :root { --hub-ink: #172b4d; --hub-muted: #61718a; --hub-teal: #087f8c; }
        html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { background: #f5f8fb !important; color: #172b4d !important; }
        [data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li, [data-testid="stCaptionContainer"],
        [data-testid="stMetricLabel"], [data-testid="stMetricValue"], label,
        .stText, .stMarkdown, p, li, h1, h2, h3, h4 { color: #172b4d !important; }
        [data-testid="stSidebar"] { background: #102b46; }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *,
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
        [data-testid="stSidebar"] label { color: #f2f8fb !important; }
        [data-testid="stSidebar"] [data-baseweb="select"] *,
        [data-testid="stSidebar"] [data-baseweb="input"] input,
        [data-testid="stSidebar"] textarea { color: #172b4d !important; }
        [data-testid="stSidebar"] [data-baseweb="select"] > div,
        [data-testid="stSidebar"] [data-baseweb="input"] > div,
        [data-testid="stSidebar"] textarea { background: #ffffff !important; }
        [role="option"] { color: #172b4d !important; background: #ffffff !important; }
        .hub-eyebrow { color: #087f8c; font-size: .78rem; font-weight: 750; letter-spacing: .12em; text-transform: uppercase; }
        .hub-title { color: #172b4d; font-size: 2rem; font-weight: 760; margin: .1rem 0 .35rem; }
        .hub-subtitle { color: #61718a; font-size: 1.02rem; margin-bottom: 1.2rem; }
        .hub-card { background: white; border: 1px solid #e3eaf1; border-radius: 14px; padding: 1rem 1.1rem; }
        .hub-card-label { color: #61718a; font-size: .82rem; }
        .hub-card-value { color: #172b4d; font-size: 1.45rem; font-weight: 720; margin-top: .2rem; }
        </style>""",
        unsafe_allow_html=True,
    )


def page_heading(title: str, subtitle: str, eyebrow: str) -> None:
    st.markdown(f'<div class="hub-eyebrow">{eyebrow}</div><div class="hub-title">{title}</div><div class="hub-subtitle">{subtitle}</div>', unsafe_allow_html=True)
