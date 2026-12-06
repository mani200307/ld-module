"""Locate the newest plan built from the currently materialized Silver dataset."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ldpipe.config import ROOT, SILVER


def plan_paths(employee_id: str) -> list[Path]:
    """Return employee plan exports in ascending version order."""
    return sorted(
        (ROOT / "outputs/plans").glob(f"{employee_id}_v*.json"),
        key=lambda path: int(path.stem.rsplit("_v", 1)[1]),
    )


def current_dataset_hash() -> str | None:
    """Return the current Silver gate-record hash when the table exists."""
    path = SILVER / "gate_records.parquet"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def latest_plan_path(employee_id: str) -> Path | None:
    """Prefer the newest plan for current Silver, falling back to newest history."""
    paths = plan_paths(employee_id)
    if not paths:
        return None
    digest = current_dataset_hash()
    if digest:
        for path in reversed(paths):
            try:
                plan = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if plan.get("versions", {}).get("dataset_hash") == digest:
                return path
    return paths[-1]
