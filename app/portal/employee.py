"""Employee-facing learning plan and schedule experience."""
from __future__ import annotations

import streamlit as st

from app.pages.common import latest_plan, run_query
from app.portal.common import demo_employees, employee_label, page_heading, render_learning_steps, render_plan_basis, render_timeline, status_label
from ldpipe.orchestration.pipeline import run_pipeline
from ldpipe.quality.gate import quarantine_ids
from ldpipe.quality.rbac import get_view


def _render_flow(status: str) -> None:
    """Make the employee's current step in the plan lifecycle visible."""
    if status == "DRAFT":
        states = [("✓", "Plan prepared", "Complete"), ("1", "Manager review", "Waiting for your manager"), ("2", "Learning and check-ins", "After approval")]
    elif status == "REJECTED":
        states = [("✓", "Plan prepared", "Complete"), ("!", "Manager review", "Update requested"), ("2", "Learning and check-ins", "After the plan is updated")]
    elif status == "APPROVED":
        states = [("✓", "Plan prepared", "Complete"), ("✓", "Manager review", "Approved"), ("3", "Learning and check-ins", "Ready to begin")]
    else:
        states = [("✓", "Plan prepared", "Complete"), ("✓", "Manager review", "Complete"), ("!", "Learning and check-ins", "Schedule needs attention")]
    with st.container(border=True):
        st.markdown("#### Your plan journey")
        columns = st.columns(3)
        for column, (icon, title, detail) in zip(columns, states):
            column.markdown(f"**{icon}  {title}**")
            column.caption(detail)


def render() -> None:
    employees = demo_employees()
    if not employees:
        page_heading("My learning", "Your personalized development plan will appear here.", "Employee workspace")
        st.info("No employee profiles are available. Generate the synthetic data with `make data` first.")
        return

    employee_ids = [row["employee_id"] for row in employees]
    selected = st.sidebar.selectbox(
        "Demo employee profile",
        employee_ids,
        format_func=lambda value: employee_label(next(row for row in employees if row["employee_id"] == value)),
        key="hub_employee_id",
    )
    employee = next(row for row in employees if row["employee_id"] == selected)
    page_heading(
        f"Welcome, {employee['name'].split()[0]}",
        "A clear plan for the skills you need next, shaped around your role and schedule.",
        "My learning",
    )
    st.caption(f"{employee.get('team', 'Your team')} · {employee.get('journey', '').replace('_', ' ').title()} journey · {selected}")

    if selected in quarantine_ids():
        st.error("A data quality gate has quarantined this profile, so any earlier plan is unavailable for review. Resolve the gate issue in the data and pipeline workspace, then rerun the pipeline.")
        return
    plan = latest_plan(selected)
    if plan is None:
        journey = employee.get("journey", "")
        if journey not in {"onboarding", "promotion", "poc"}:
            st.info(f"This profile is in the roster as **{journey.replace('_', ' ').title() or 'Unassigned'}**. Plan preparation currently supports onboarding, promotion, and PoC journeys; this profile needs a supported journey and its source evidence before a plan can be drafted.")
        else:
            st.markdown("### Your development plan is ready to create")
            st.write("We’ll use your current role information and the approved learning catalogue to draft a plan for your journey.")
            if st.button("Create my learning plan", type="primary"):
                with st.spinner("Building your personalized plan…"):
                    run_pipeline(only_employee=selected)
                st.rerun()
            st.caption("Your manager reviews the draft before it becomes your active plan.")
        return

    visible = get_view(
        "employee",
        [{"employee_id": selected, "plan": plan}],
        selected,
        data_class="plans",
        actor_id=selected,
        employee_actor_id=selected,
    )
    if not visible:
        st.error("This plan is not available to the selected employee profile.")
        return
    plan = visible[0]["plan"]
    status = plan.get("status", "DRAFT")
    if status == "DRAFT":
        st.info("Your plan is a draft and is waiting for your manager to review it.")
    elif status == "APPROVED":
        st.success("Your manager approved this plan. You can follow the learning steps below.")
    elif status == "REJECTED":
        st.warning("Your manager requested an update. A revised plan will appear here after review.")
    elif status == "AT_RISK":
        st.warning("A schedule change may affect your target dates. Your manager can review the available options.")
    _render_flow(status)

    decisions = run_query(
        "SELECT action,note,created_at FROM approvals WHERE plan_id=? ORDER BY created_at DESC LIMIT 1",
        (plan.get("plan_id", ""),),
    )
    if decisions and decisions[0].get("note"):
        action = decisions[0].get("action")
        if action in {"REJECT", "EDIT_NOTE"}:
            with st.container(border=True):
                st.markdown("#### Note from your manager")
                st.write(decisions[0]["note"])

    modules = plan.get("modules", [])
    weekly_hours = plan.get("features", {}).get("weekly_available_hours", employee.get("weekly_hours", "—"))
    target_date = max((module.get("end_date", "") for module in modules), default="—")
    c1, c2, c3 = st.columns(3)
    c1.metric("Plan status", status_label(status))
    c2.metric("Learning steps", len(modules))
    c3.metric("Time set aside", f"{weekly_hours:g} hrs / week" if isinstance(weekly_hours, (int, float)) else f"{weekly_hours} hrs / week")
    if target_date != "—":
        st.caption(f"Current target finish: {target_date}")

    st.subheader("Your learning path")
    st.write("Work through the steps in order. Open each one to see the practice task and how your reviewer will assess it.")
    render_plan_basis(plan, "employee", selected)
    render_learning_steps(plan)

    with st.expander("View your schedule"):
        render_timeline(plan)
        st.caption("If work commitments change, contact your manager to review the learning timeline.")

    with st.expander("About this recommendation"):
        st.write(f"This plan was prepared for your **{plan.get('journey', 'development').replace('_', ' ')}** journey as of {plan.get('as_of', 'the latest review')}.")
        st.caption("The plan is a recommendation. Your manager remains responsible for reviewing it.")
