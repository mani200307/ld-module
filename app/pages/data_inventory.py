"""Read-only inventory of people, source evidence, derived skills and catalogue."""
from __future__ import annotations

import csv
import json
from typing import Any

import pyarrow.parquet as pq
import streamlit as st
import yaml

from app.pages.common import latest_manifest, latest_plan, page_header
from ldpipe.config import RAW, ROOT, SILVER
from ldpipe.quality.pii import mask
from ldpipe.quality.gate import SALT


def _roster() -> list[dict[str, str]]:
    path = RAW / "profiles/employees.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _silver_employee(employee_id: str) -> dict[str, Any] | None:
    path = SILVER / "gate_records.parquet"
    if not path.exists():
        return None
    return next((row for row in pq.read_table(path).to_pylist() if row.get("employee_id") == employee_id), None)


def _catalogue() -> list[dict[str, Any]]:
    path = SILVER / "modules.parquet"
    return pq.read_table(path).to_pylist() if path.exists() else []


def render() -> None:
    page_header("People and catalogue", "Trace what is loaded, what the pipeline derived, and which modules are available.")
    manifest = latest_manifest()
    if manifest:
        st.caption(f"Shared data run `{manifest['run_id']}` · dataset `{manifest.get('dataset_hash', '—')}` · rules `{manifest.get('rules_version', '—')}")
    else:
        st.info("No completed pipeline run yet. Generate data with `make data`, then run the pipeline from Overview.")

    roster = _roster()
    modules = _catalogue()
    silver_path = SILVER / "gate_records.parquet"
    silver_count = pq.read_table(silver_path).num_rows if silver_path.exists() else 0
    a, b, c = st.columns(3)
    a.metric("Synthetic employee profiles", len(roster))
    b.metric("Profiles in Silver", silver_count)
    c.metric("Preloaded learning modules", len(modules))

    if roster:
        labels = {row["employee_id"]: f"{row.get('name', row['employee_id'])} · {row.get('journey', '').replace('_', ' ').title()}" for row in roster}
        employee_id = st.selectbox("Inspect an employee", list(labels), format_func=labels.get, key="catalog_employee")
        employee = next(row for row in roster if row["employee_id"] == employee_id)
        plan = latest_plan(employee_id)
        silver = _silver_employee(employee_id)

        st.subheader(labels[employee_id])
        left, right = st.columns(2)
        with left:
            st.markdown("**Roster profile**")
            st.json({key: employee.get(key) for key in ("employee_id", "journey", "team", "grade", "manager_id", "shift_pattern", "join_date", "weekly_hours")})
        with right:
            st.markdown("**Gated Silver snapshot**")
            if silver:
                snapshot = {key: silver.get(key) for key in ("journey", "jd_version", "current_skills", "observed_skills", "skill_ratings", "required_skills", "current_levels", "target_levels", "current_stack", "target_stack", "fallback_used", "gate_version") if key in silver}
                if "current_skills" in snapshot:
                    snapshot["current_skills (feature proxy; not proficiency)"] = snapshot.pop("current_skills")
                st.json(snapshot)
            else:
                st.info("This profile has not reached Silver. Run the quality gate from Overview.")

        evidence = (plan or {}).get("profile_evidence") or {}
        source_files = evidence.get("source_files") or (silver or {}).get("source_files") or []
        st.markdown("#### Source files used")
        if source_files:
            st.dataframe(
                [{"Source": item.get("source_type"), "File": item.get("path"), "Used for": item.get("used_for"), "SHA-256": item.get("sha256", "")[:16] + "…"} for item in source_files],
                hide_index=True,
                width="stretch",
            )
        else:
            st.info("Run the quality gate and plan stage to create the source-to-plan lineage view.")

        if source_files:
            with st.expander("Masked source evidence previews"):
                st.caption("Previews are read from shared `data/raw` source files. Known phone, email, address, PAN, and Aadhaar patterns are masked before display.")
                for source in source_files:
                    relative = source.get("path", "")
                    candidate = (ROOT / relative).resolve()
                    if not candidate.is_relative_to(RAW.resolve()) or not candidate.is_file():
                        continue
                    try:
                        raw_text = candidate.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        continue
                    masked_text, counts, _ = mask(raw_text, SALT)
                    title = f"{source.get('source_type', 'source').replace('_', ' ').title()} · {relative}"
                    with st.expander(title):
                        st.caption(f"Pipeline use: {source.get('used_for', '—')} · file hash: {source.get('sha256', '')[:16]}…")
                        if counts:
                            st.caption("Masked patterns: " + ", ".join(f"{kind} ({count})" for kind, count in counts.items()))
                        st.code(masked_text, language="json" if candidate.suffix == ".json" else "text", wrap_lines=True)

        if plan:
            st.markdown(f"#### Derived skill gaps · plan {plan['plan_id']} · {plan['status']}")
            basis = plan.get("gap_basis", [])
            st.dataframe(
                [{"Skill focus": item.get("skill"), "Current level": item.get("current_level"), "Target level": item.get("target_level"), "Why it is a focus": item.get("reason"), "Evidence files": ", ".join(source.get("path", "") for source in item.get("sources", []))} for item in basis],
                hide_index=True,
                width="stretch",
            )
            st.markdown("#### Modules selected for those skills")
            st.dataframe(
                [{"Order": item.get("ordinal"), "Module": item.get("title"), "Matched skills": ", ".join(item.get("matched_skills", [])) or "Foundation / prerequisite", "Prerequisites": ", ".join(item.get("prerequisite_ids", [])) or "—", "Dates": f"{item.get('start_date')} → {item.get('end_date')}"} for item in plan.get("modules", [])],
                hide_index=True,
                width="stretch",
            )
            st.caption(f"As of {plan.get('as_of')} · scoring `{plan.get('versions', {}).get('scoring_version')}` · feature registry `{plan.get('versions', {}).get('registry_version')}` · Silver hash `{plan.get('versions', {}).get('dataset_hash', '')[:16]}…")
        else:
            st.info("No generated plan for this employee yet.")

    with st.expander("Preloaded skills and learning modules"):
        taxonomy_path = ROOT / "config/skills_taxonomy.yaml"
        taxonomy = yaml.safe_load(taxonomy_path.read_text()) if taxonomy_path.exists() else {}
        st.caption(f"Skill taxonomy: {len((taxonomy or {}).get('skills', {}))} canonical skills · resume mentions indicate exposure, not validated proficiency")
        st.dataframe([{"Skill": skill, "Recognized terms": ", ".join(aliases)} for skill, aliases in (taxonomy or {}).get("skills", {}).items()], hide_index=True, width="stretch")
        st.caption(f"Learning catalogue: {len(modules)} modules loaded into Silver from `data/raw/catalogues/modules.csv`.")
        if modules:
            st.dataframe([{"ID": row["module_id"], "Module": row["title"], "Skills": ", ".join(row.get("skills") or []), "Track": ", ".join(row.get("tracks") or []), "Hours": row.get("duration_hours"), "Prerequisites": ", ".join(row.get("prerequisites") or []) or "—", "Version": row.get("version")} for row in modules], hide_index=True, width="stretch")

    st.caption("Read-only catalog view. Raw source previews are masked before display; Silver stores only gated records. No create, update, or delete actions are enabled here.")
