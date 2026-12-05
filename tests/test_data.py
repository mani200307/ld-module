"""Acceptance checks for the deterministic synthetic dataset."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_employee_and_module_counts_and_cases() -> None:
    with (ROOT / "data/raw/profiles/employees.csv").open(encoding="utf-8") as f:
        employees = list(csv.DictReader(f))
    assert len(employees) == 40
    ids = {row["employee_id"] for row in employees}
    assert {"EMP-1001", "EMP-2001", "EMP-3001"} <= ids
    with (ROOT / "data/raw/catalogues/modules.csv").open(encoding="utf-8") as f:
        modules = list(csv.DictReader(f))
    assert len(modules) >= 30


def test_prerequisite_graph_is_acyclic_and_depth_three() -> None:
    with (ROOT / "data/raw/catalogues/modules.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    graph = {r["module_id"]: r["prerequisites"].split(";") if r["prerequisites"] else [] for r in rows}
    visiting: set[str] = set()
    memo: dict[str, int] = {}
    def depth(node: str) -> int:
        assert node not in visiting, "cycle in prerequisite graph"
        if node in memo: return memo[node]
        visiting.add(node)
        value = 0 if not graph[node] else 1 + max(depth(p) for p in graph[node])
        visiting.remove(node); memo[node] = value
        return value
    assert max(depth(n) for n in graph) >= 3


def test_malformed_records_have_targeted_defects() -> None:
    base = ROOT / "data/raw/profiles/malformed"
    records = {n: json.loads((base / f"EMP-{n}.json").read_text()) for n in range(9001, 9006)}
    assert "jd_version" not in records[9001]
    assert all(token in records[9002]["resume"] for token in ("2345 6789 0123", "ABCDE1234F", "9876543210", "fake@example.test"))
    assert records[9003]["verdict"] == "Reject" and all(v == 5 for v in records[9003]["ratings"].values()) and records[9003]["join_date"] > "2026-12-14"
    assert records[9004]["jd_version"] == "v1" and records[9004]["missing_schedule"]
    assert "employee_id" not in records[9005] and records[9005]["journey"] == "unknown"
    assert (base / "EMP-9999.json").exists()


def test_labels_are_separate_and_manifest_matches() -> None:
    assert not list((ROOT / "data/raw").rglob("*outcomes*"))
    manifest = (ROOT / "data/raw/MANIFEST.sha256").read_text().splitlines()
    for line in manifest:
        expected, rel = line.split("  ", 1)
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == expected


def test_generation_is_byte_deterministic() -> None:
    manifest = ROOT / "data/raw/MANIFEST.sha256"
    subprocess.run([sys.executable, str(ROOT / "scripts/generate_data.py")], check=True)
    before = manifest.read_bytes()
    subprocess.run([sys.executable, str(ROOT / "scripts/generate_data.py")], check=True)
    assert manifest.read_bytes() == before
