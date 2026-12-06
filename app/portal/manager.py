"""Manager-facing team review and schedule planning experience."""
from __future__ import annotations

from datetime import date, timedelta
import uuid

import streamlit as st

from app.pages.common import latest_plan
from app.portal.common import directory, employee_label, page_heading, render_learning_steps, render_plan_basis, render_timeline, status_label
from app.services.reviews import save_plan_decision
from ldpipe.orchestration.pipeline import run_pipeline
from ldpipe.engine.events import enqueue_event, mark_event
from ldpipe.engine.listener import process_event
from ldpipe.engine.scheduler import recalculate
from ldpipe.quality.gate import quarantine_ids
from ldpipe.quality.rbac import get_view, manager_team_ids


def _schedule_preview(plan: dict) -> None:
    """Offer an existing-engine preview and versioned schedule update."""
    with st.expander("Adjust a learning schedule"):
        st.write("Preview a capacity change or an absence/work block. These events move dates only; they never change the skill assessment or recommendation relevance.")
        event_labels = {
            "CAPACITY_OVERRIDE": "Change weekly learning capacity",
            "LEAVE_APPROVED": "Record leave or an unexpected absence",
            "RELEASE_CRUNCH": "Block time for a delivery crunch",
            "TRAVEL": "Block time for travel",
        }
        event_type = st.selectbox(
            "Schedule change",
            list(event_labels),
            format_func=event_labels.get,
            key=f"hub_event_type_{plan['employee_id']}",
        )
        current = float(plan.get("features", {}).get("weekly_available_hours", 6.0))
        capacity = current
        if event_type == "CAPACITY_OVERRIDE":
            capacity = st.slider(
                "Weekly learning hours",
                min_value=1.5,
                max_value=6.0,
                value=min(6.0, max(1.5, current)),
                step=0.5,
                key=f"hub_capacity_{plan['employee_id']}",
            )
        effective = st.date_input("Effective from", value=date.fromisoformat(plan.get("as_of", date.today().isoformat())), key=f"hub_effective_{plan['employee_id']}")
        duration = 1
        if event_type in {"LEAVE_APPROVED", "RELEASE_CRUNCH", "TRAVEL"}:
            duration = st.number_input("Days unavailable", min_value=1, max_value=90, value=5, key=f"hub_block_days_{plan['employee_id']}")
        event_id = f"HUB-{uuid.uuid4().hex[:10]}"
        event = {
            "event_id": event_id,
            "idempotency_key": event_id,
            "employee_id": plan["employee_id"],
            "event_type": event_type,
            "starts_at": effective.isoformat(),
            "ends_at": (effective + timedelta(days=int(duration) - 1)).isoformat(),
            "capacity_hours": capacity,
        }
        proposed, diff = recalculate(plan, event, capacity_after=capacity, what_if=True)
        before, after = st.columns(2)
        with before:
            st.markdown("**Current timeline**")
            render_timeline(plan, height_per_module=24)
        with after:
            st.markdown("**Proposed timeline**")
            render_timeline(proposed, height_per_module=24)
        changes = [
            {"Learning step": change["module_id"], "Change": change["field"].replace("_", " "), "Current": change["old_value"], "Proposed": change["new_value"], "Reason": change["reason"]}
            for change in diff.get("changes", [])
            if change.get("field") in {"start_date", "end_date", "checkpoint_date", "deferred"}
        ]
        if changes:
            st.dataframe(changes, hide_index=True, width="stretch")
        else:
            st.caption("This change does not move any remaining learning steps.")
        if st.button("Save schedule update", type="primary", key=f"hub_save_schedule_{plan['employee_id']}"):
            enqueue_event(event)
            result = process_event(event)
            mark_event(event_id, "PROCESSED")
            st.success(f"Schedule saved as version {result['to_version']}.")
            st.rerun()


def render() -> None:
    roster = directory()
    quarantined = quarantine_ids()
    plans_by_employee = {
        row["employee_id"]: None if row["employee_id"] in quarantined else latest_plan(row["employee_id"])
        for row in roster
    }
    manager_ids = sorted({row.get("manager_id", "") for row in roster if row.get("manager_id")})
    if not manager_ids:
        page_heading("Team learning", "Review plans and support your team’s development.", "Manager workspace")
        st.info("No manager identities are available. Generate the synthetic data with `make data` first.")
        return

    manager_id = st.sidebar.selectbox("Demo manager account", manager_ids, key="hub_manager_id")
    reports = [row for row in roster if row.get("employee_id") in manager_team_ids(manager_id)]
    active_reports = [row for row in reports if plans_by_employee.get(row["employee_id"]) is not None]
    pending = [row for row in active_reports if plans_by_employee[row["employee_id"]].get("status") == "DRAFT"]

    page_heading("Team learning", "Review development plans and keep learning realistic alongside delivery work.", "Manager workspace")
    st.caption(f"{manager_id} · {len(reports)} direct reports in the synthetic roster")
    a, b, c = st.columns(3)
    a.metric("Plans to review", len(pending))
    b.metric("Active plans", len(active_reports))
    c.metric("People in your team", len(reports))

    queue = [
        {
            "Employee": row.get("name", row["employee_id"]),
            "Employee ID": row["employee_id"],
            "Journey": row.get("journey", "").replace("_", " ").title(),
            "Plan status": (
                status_label(plans_by_employee[row["employee_id"]].get("status", "DRAFT"))
                if plans_by_employee.get(row["employee_id"])
                else "Blocked by quality gate"
                if row["employee_id"] in quarantined
                else "Journey not supported"
                if row.get("journey") not in {"onboarding", "promotion", "poc"}
                else "Draft not prepared"
            ),
        }
        for row in reports
    ]
    with st.container(border=True):
        st.markdown("#### Team overview")
        if queue:
            st.dataframe(queue, hide_index=True, width="stretch")
        else:
            st.info("No direct reports are assigned to this demo manager.")

    eligible_to_prepare = [
        row for row in reports
        if row.get("journey") in {"onboarding", "promotion", "poc"}
        and plans_by_employee.get(row["employee_id"]) is None
        and row["employee_id"] not in quarantined
    ]
    if eligible_to_prepare:
        with st.container(border=True):
            st.markdown("#### Prepare a draft plan")
            st.caption("You can start a draft for a supported team journey here. It stays in review until you check the evidence and approve it.")
            prepare_id = st.selectbox(
                "Team member",
                [row["employee_id"] for row in eligible_to_prepare],
                format_func=lambda value: employee_label(next(row for row in eligible_to_prepare if row["employee_id"] == value)),
                key="hub_prepare_employee",
            )
            if st.button("Prepare draft plan", type="primary", key="hub_prepare_plan"):
                try:
                    with st.spinner("Running the shared pipeline and preparing a draft…"):
                        run_pipeline(only_employee=prepare_id)
                    st.success("Draft prepared. It is ready for your review and is not approved yet.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not prepare the draft: {exc}")

    if not active_reports:
        if eligible_to_prepare:
            st.info("There are no existing plans to review yet. Prepare a draft above; it will appear here after the pipeline finishes.")
        elif reports:
            st.info("This team has no reviewable plans. The listed profiles are either roster-only journeys that are not supported for plan generation yet, or records blocked by a quality gate.")
        else:
            st.info("No direct reports are assigned to this demo manager.")
        return

    plan_options = [row["employee_id"] for row in active_reports]
    selected = st.selectbox(
        "Review a team member",
        plan_options,
        format_func=lambda value: employee_label(next(row for row in active_reports if row["employee_id"] == value)),
        key="hub_review_employee",
    )
    plan = plans_by_employee[selected]
    visible = get_view(
        "manager",
        [{"employee_id": selected, "plan": plan}],
        selected,
        data_class="plans",
        actor_id=manager_id,
        manager_id=manager_id,
    )
    if not visible:
        st.error("Access denied. Managers can only review plans for employees in their assigned team.")
        return
    plan = visible[0]["plan"]
    employee = next(row for row in active_reports if row["employee_id"] == selected)
    st.subheader(f"{employee.get('name', selected)}’s development plan")
    st.caption(f"{employee.get('team', 'Team')} · {employee.get('journey', '').replace('_', ' ').title()} · {selected} · Version {plan.get('version', 1)}")
    st.info(f"Current status: **{status_label(plan.get('status', 'DRAFT'))}**")
    if plan.get("at_risk_options"):
        st.warning("The current timeline needs a decision. Review these options with the employee.")
        st.dataframe(plan["at_risk_options"], hide_index=True, width="stretch")
    render_plan_basis(plan, "manager", manager_id, manager_id)
    render_learning_steps(plan)

    if plan.get("status") in {"DRAFT", "REJECTED"}:
        with st.container(border=True):
            st.markdown("#### Your review")
            st.caption("Before approval, confirm the profile context, evidence behind the focus skills, and the proposed learning steps.")
            profile_checked = st.checkbox("I checked the employee profile and source records.", key=f"hub_check_profile_{selected}")
            evidence_checked = st.checkbox("I reviewed the skill focus and its evidence, including any unverified areas.", key=f"hub_check_evidence_{selected}")
            plan_checked = st.checkbox("I reviewed the module matches, prerequisites, schedule, and evaluation rubrics.", key=f"hub_check_plan_{selected}")
            note = st.text_area("Notes for the employee", key=f"hub_review_note_{selected}", placeholder="Add context or changes for this plan…")
            st.caption("A note is required when requesting changes or saving an edit note.")
            approve, request_changes, save_note = st.columns(3)
            ready_to_approve = profile_checked and evidence_checked and plan_checked
            if approve.button("Approve plan", type="primary", disabled=not ready_to_approve, key=f"hub_approve_{selected}"):
                save_plan_decision(plan, "manager", manager_id, "APPROVE", note)
                st.success("Plan approved. The employee can now see it as ready to follow.")
                st.rerun()
            if request_changes.button("Request changes", disabled=not note.strip(), key=f"hub_reject_{selected}"):
                save_plan_decision(plan, "manager", manager_id, "REJECT", note)
                st.success("Review saved. The plan now needs an update.")
                st.rerun()
            if save_note.button("Save note", disabled=not note.strip(), key=f"hub_note_{selected}"):
                save_plan_decision(plan, "manager", manager_id, "EDIT_NOTE", note)
                st.success("Your note was saved; the plan remains in review.")
                st.rerun()
    elif plan.get("status") == "APPROVED":
        st.success("This plan is approved and ready for the employee to follow.")
    else:
        st.warning("Review the schedule options and discuss the next step with the employee.")

    _schedule_preview(plan)
