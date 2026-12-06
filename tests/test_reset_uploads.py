from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ldpipe.ingestion.uploads import save_dataset_zip
from ldpipe.storage.reset import CONFIRMATION_PHRASE, clear_local_data


def test_clear_local_data_requires_exact_confirmation_and_preserves_code(tmp_path):
    (tmp_path / "data/raw/profiles").mkdir(parents=True)
    (tmp_path / "data/raw/profiles/employees.csv").write_text("employee_id\nEMP-1\n")
    (tmp_path / "outputs/plans").mkdir(parents=True)
    (tmp_path / "outputs/plans/plan.json").write_text("{}")
    (tmp_path / "config.yaml").write_text("preserve")
    with pytest.raises(PermissionError):
        clear_local_data(tmp_path, "clear")
    removed = clear_local_data(tmp_path, CONFIRMATION_PHRASE)
    assert "data/raw" in removed and "outputs" in removed
    assert not (tmp_path / "data/raw").exists()
    assert not (tmp_path / "outputs").exists()
    assert (tmp_path / "config.yaml").read_text() == "preserve"


def test_dataset_zip_unpacks_only_supported_paths(tmp_path, monkeypatch):
    monkeypatch.setattr("ldpipe.ingestion.uploads.RAW", tmp_path / "raw")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("data/raw/profiles/employees.csv", "employee_id,journey\nEMP-1001,onboarding\n")
        archive.writestr("data/raw/profiles/jds/JD-BACKEND_v3.json", "{}")
    paths = save_dataset_zip(buffer.getvalue())
    assert len(paths) == 2
    assert all(path.is_file() for path in paths)


def test_dataset_zip_rejects_path_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr("ldpipe.ingestion.uploads.RAW", tmp_path / "raw")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("profiles/employees.csv", "employee_id\nEMP-1\n")
        archive.writestr("profiles/../../outside.txt", "synthetic")
    with pytest.raises(ValueError):
        save_dataset_zip(buffer.getvalue())
