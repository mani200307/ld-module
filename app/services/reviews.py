"""Thin UI adapter for shared, permission-checked plan review actions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ldpipe.config import ROOT
from ldpipe.orchestration.reviews import record_decision


def save_plan_decision(plan: dict[str, Any], role: str, reviewer_id: str, action: str, note: str = "") -> str:
    """Persist a reviewer action and keep its human-readable plan export current."""
    status = record_decision(plan["plan_id"], reviewer_id, role, action, note)
    plan["status"] = status
    path: Path = ROOT / "outputs/plans" / f"{plan['employee_id']}_v{plan['version']}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)
    return status
