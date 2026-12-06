"""Local synthetic-data intake and pipeline trigger."""
from __future__ import annotations

import csv
import streamlit as st
from scripts.generate_data import generate as generate_sample_dataset

from app.pages.common import page_header
from ldpipe.config import RAW, ROOT
from ldpipe.ingestion.uploads import UPLOAD_CATEGORIES, save_dataset_zip, save_upload
from ldpipe.orchestration.pipeline import run_pipeline
from ldpipe.storage.reset import CONFIRMATION_PHRASE, clear_local_data


def _supported_employee_ids() -> list[str]:
    """List employee IDs in journeys the current planner can generate."""
    roster_path = RAW / "profiles/employees.csv"
    if not roster_path.exists():
        return []
    with roster_path.open(encoding="utf-8", newline="") as stream:
        return sorted(row["employee_id"] for row in csv.DictReader(stream) if row.get("journey") in {"onboarding", "promotion", "poc"})


def render() -> None:
    page_header("Data intake", "Add synthetic source files to the shared local dataset, then run the pipeline.")
    st.info("Use synthetic or anonymized inputs only. Uploads are stored locally under data/raw, then copied into Bronze during ingestion and shared by both apps.")
    st.caption("Files must follow the documented category schemas. Batch plans are generated for every supported onboarding, promotion, or PoC profile in the dataset. Real employee personal data is not permitted in this assignment prototype.")
    st.markdown("#### Generate a sample dataset")
    st.caption("Creates the built-in synthetic dataset with seed 42. The same 40 employee profiles, catalogue, schedule fixtures, and labels are recreated each time.")
    replace_dataset = st.checkbox(
        "I understand this replaces the current data/raw and data/labels contents, including uploaded inputs.",
        key="generate_sample_replace_ack",
    )
    if st.button("Generate built-in sample dataset", disabled=not replace_dataset):
        try:
            generate_sample_dataset(ROOT)
            generated_files = sorted(path for path in (RAW / "profiles").rglob("*") if path.is_file())
            generated_files.extend(sorted(path for path in (RAW / "catalogues").rglob("*") if path.is_file()))
            generated_files.extend(sorted(path for path in (RAW / "schedule").rglob("*") if path.is_file()))
            generated_files.extend(sorted(path for path in (RAW / "adhoc").rglob("*") if path.is_file()))
            st.session_state["intake_saved_paths"] = [str(path) for path in generated_files]
            st.session_state["intake_saved_mode"] = "Batch · refresh the full dataset"
            st.session_state["intake_saved_employee"] = None
            st.success(f"Generated the deterministic sample dataset ({len(generated_files)} source files). Run the batch pipeline below to ingest it.")
        except OSError as exc:
            st.error(f"Could not generate the sample dataset: {exc}")
    st.markdown("#### Load a company dataset")
    st.caption("Upload a ZIP containing profiles/employees.csv and the supported profiles/, catalogues/, schedule/, and adhoc/ folders. Clear the current local dataset first if you are switching companies.")
    dataset_zip = st.file_uploader("Company dataset ZIP", type=["zip"], key="company_dataset_zip")
    if st.button("Load dataset into local input store", disabled=dataset_zip is None):
        try:
            written = save_dataset_zip(dataset_zip.getvalue())
            st.session_state["intake_saved_paths"] = [str(path) for path in written]
            st.session_state["intake_saved_mode"] = "Batch · refresh the full dataset"
            st.session_state["intake_saved_employee"] = None
            st.success(f"Loaded {len(written)} source files locally. Run the batch pipeline below to ingest them into Bronze.")
        except ValueError as exc:
            st.error(str(exc))
    category = st.selectbox("Input category", sorted(UPLOAD_CATEGORIES), format_func=lambda value: {
        "profiles": "Employee/profile source",
        "catalogues": "Learning catalogue or rubric",
        "schedule": "Schedule/capacity feed",
        "adhoc": "Ad-hoc note or brief",
    }[value])
    mode = st.selectbox("Run mode", ["Batch · refresh the full dataset", "On-demand · one employee", "Ad-hoc · one employee document"])
    employee_id = None
    if mode != "Batch · refresh the full dataset":
        employee_ids = _supported_employee_ids()
        employee_id = st.selectbox("Employee ID", employee_ids) if employee_ids else None
    files = st.file_uploader("Choose input file(s)", type=["csv", "json", "txt", "md"], accept_multiple_files=True)
    if mode.startswith("Ad-hoc") and category != "adhoc":
        st.warning("Choose the adhoc input category for this run mode.")
    if mode.startswith("Ad-hoc"):
        st.caption("Ad-hoc files are ingested and parsed into staging. The current plan generator does not yet use arbitrary uploaded notes as skill evidence.")
    if st.button("Save uploads locally", type="primary", disabled=not files or (mode != "Batch · refresh the full dataset" and not employee_id) or (mode.startswith("Ad-hoc") and category != "adhoc")):
        saved = []
        for uploaded in files or []:
            try:
                path = save_upload(uploaded.name, uploaded.getvalue(), category, employee_id)
                saved.append(path)
            except ValueError as exc:
                st.error(f"{uploaded.name}: {exc}")
        if saved:
            st.session_state["intake_saved_paths"] = [str(path) for path in saved]
            st.session_state["intake_saved_mode"] = mode
            st.session_state["intake_saved_employee"] = employee_id
            st.success(f"Saved {len(saved)} file(s) locally. Ingestion will copy them into Bronze.")
            st.dataframe([{"File": path, "Local input store": str(ROOT / path.relative_to(ROOT))} for path in saved], hide_index=True)
    st.divider()
    st.markdown("#### Run the pipeline")
    saved_paths = st.session_state.get("intake_saved_paths", [])
    if saved_paths:
        st.caption(f"Saved uploads awaiting processing: {len(saved_paths)}")
    saved_mode = st.session_state.get("intake_saved_mode", mode)
    saved_employee = st.session_state.get("intake_saved_employee", employee_id)
    can_run = bool(saved_paths) and (saved_mode == "Batch · refresh the full dataset" or bool(saved_employee))
    if st.button("Run now", disabled=not can_run):
        only_employee = saved_employee if saved_mode != "Batch · refresh the full dataset" else None
        with st.spinner("Ingesting source files, updating shared stores, and preparing draft plans…"):
            result = run_pipeline(only_employee=only_employee)
        st.session_state.pop("intake_saved_paths", None)
        st.success(f"Pipeline completed · run {result['run_id']}")
        st.dataframe([{"Stage": name, "Status": row.get("status"), "Records": row.get("record_count", 0)} for name, row in result["stages"].items()], hide_index=True)
        st.caption(f"Run manifest: outputs/runs/{result['run_id']}/manifest.json")
    st.divider()
    st.markdown("#### Clear local dataset and generated outputs")
    st.warning("This permanently deletes uploaded/generated inputs, Bronze, Silver, labels, local databases, plans, reports, logs, and run outputs. It preserves application code and configuration.")
    acknowledge = st.checkbox("I understand this deletes all local dataset and generated output files.", key="clear_data_ack")
    phrase = st.text_input(f"Type {CONFIRMATION_PHRASE} to enable reset", key="clear_data_phrase")
    if st.button("Clear all local data", type="secondary", disabled=not (acknowledge and phrase == CONFIRMATION_PHRASE)):
        removed = clear_local_data(ROOT, phrase)
        for key in ("intake_saved_paths", "intake_saved_mode", "intake_saved_employee"):
            st.session_state.pop(key, None)
        st.success("Cleared: " + ", ".join(removed))
        st.info("Upload a standardized company dataset above, then run its pipeline.")
