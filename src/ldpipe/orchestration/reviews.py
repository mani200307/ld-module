"""Persist human review decisions for training plans."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ldpipe.config import OLTP

AUTHORIZED_REVIEWERS = {"manager", "l_and_d_partner"}
DECISIONS = {"APPROVE": "APPROVED", "REJECT": "REJECTED", "EDIT_NOTE": "DRAFT"}


def record_decision(
    plan_id: str,
    reviewer_id: str,
    reviewer_role: str,
    action: str,
    note: str = "",
    *,
    database: Path = OLTP,
) -> str:
    """Record an authorized decision and return its resulting plan status.

    Raises ``PermissionError`` for unauthorized roles and ``ValueError`` for
    unsupported actions or unknown plans. Writes the approval row and status
    in one SQLite transaction.
    """
    if reviewer_role not in AUTHORIZED_REVIEWERS:
        raise PermissionError("Only a manager or L&D partner may decide a plan")
    if action not in DECISIONS:
        raise ValueError(f"Unsupported review action: {action}")
    status = DECISIONS[action]
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(database) as con:
        exists = con.execute("SELECT 1 FROM plans WHERE plan_id=?", (plan_id,)).fetchone()
        if not exists:
            raise ValueError(f"Unknown plan: {plan_id}")
        approval_id = f"APR-{plan_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
        con.execute(
            "INSERT INTO approvals(approval_id,plan_id,reviewer_id,reviewer_role,action,note,created_at) VALUES(?,?,?,?,?,?,?)",
            (approval_id, plan_id, reviewer_id, reviewer_role, action, note, now),
        )
        con.execute("UPDATE plans SET status=? WHERE plan_id=?", (status, plan_id))
    return status
