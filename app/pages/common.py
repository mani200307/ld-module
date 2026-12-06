"""Shared read-only UI helpers; business rules remain in ldpipe modules."""
from __future__ import annotations
import json,sqlite3
from pathlib import Path
from typing import Any
import streamlit as st
from ldpipe.config import ROOT,OLTP
from ldpipe.engine.plan_store import latest_plan_path,plan_paths as stored_plan_paths

def latest_manifest()->dict[str,Any]|None:
    paths=sorted((ROOT/'outputs/runs').glob('*/manifest.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    for path in paths:
        try:
            manifest=json.loads(path.read_text())
        except (OSError,json.JSONDecodeError):
            continue
        if manifest.get('run_id') and isinstance(manifest.get('stages'),dict):return manifest
    return None
def plan_paths(employee_id:str)->list[Path]:
    return stored_plan_paths(employee_id)
def latest_plan(employee_id:str)->dict[str,Any]|None:
    path=latest_plan_path(employee_id)
    return json.loads(path.read_text()) if path else None
def available_employees()->list[str]:
    return sorted({p.name.split('_v',1)[0] for p in (ROOT/'outputs/plans').glob('EMP-*_v*.json')})
def run_query(sql:str,params:tuple=())->list[dict[str,Any]]:
    with sqlite3.connect(OLTP) as con:
        con.row_factory=sqlite3.Row
        try:return [dict(r) for r in con.execute(sql,params)]
        except sqlite3.OperationalError:return []
def page_header(title:str,subtitle:str)->None:
    st.title(title);st.caption(subtitle)
