"""Guarded reset of local dataset and generated runtime artifacts."""
from __future__ import annotations

import shutil
from pathlib import Path

CONFIRMATION_PHRASE = "CLEAR ALL LOCAL DATA"
RESET_PATHS = (
    "data/raw", "data/bronze", "data/staging", "data/silver", "data/quarantine",
    "data/olap", "data/vector", "data/oltp", "data/labels", "outputs",
)


def clear_local_data(root: Path, confirmation: str) -> list[str]:
    """Remove input, derived stores, labels, and outputs under a project root.

    Requires the exact confirmation phrase; source code and config are preserved.
    """
    project = root.resolve()
    if project == Path("/") or len(project.parts) < 3:
        raise ValueError("Refusing to reset an unsafe project root.")
    if confirmation != CONFIRMATION_PHRASE:
        raise PermissionError(f"Type {CONFIRMATION_PHRASE!r} to clear local data.")
    removed: list[str] = []
    for relative in RESET_PATHS:
        target = project / relative
        if target.resolve().parent != (project / Path(relative).parent).resolve():
            raise ValueError(f"Unsafe reset target: {relative}")
        if target.is_symlink():
            target.unlink()
            removed.append(relative)
        elif target.is_dir():
            shutil.rmtree(target)
            removed.append(relative)
        elif target.exists():
            target.unlink()
            removed.append(relative)
    return removed
