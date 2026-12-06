"""Generate deterministic, fictional Northwind L&D fixtures.

Inputs: no external data; fixed seed and reference date. Outputs: data/raw and
data/labels. Failure: raises OSError if files cannot be written.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2026-12-14"
SEED = 42
NAMES = ["Aarav Mehta", "Ananya Iyer", "Vihaan Nair", "Diya Shah", "Arjun Rao", "Mira Menon", "Kabir Das", "Ishita Bose", "Rohan Kulkarni", "Tara Pillai"]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def generate(root: Path = ROOT) -> None:
    """Recreate the deterministic synthetic dataset under ``root``.

    Existing ``data/raw`` and ``data/labels`` directories under the selected
    root are replaced. Output bytes are stable across runs.
    """
    raw = root / "data/raw"
    labels = root / "data/labels"
    if raw.exists():
        shutil.rmtree(raw)
    if labels.exists():
        shutil.rmtree(labels)
    random.seed(SEED)
    employees: list[dict[str, Any]] = []
    for i in range(40):
        eid = {0: "EMP-1001", 1: "EMP-2001", 2: "EMP-3001"}.get(i, f"EMP-{1000+i:04d}")
        employees.append({"employee_id": eid, "name": NAMES[i % len(NAMES)], "journey": "onboarding" if i == 0 else "promotion" if i == 1 else "poc" if i == 2 else "background", "shift_pattern": ["day", "rotational", "night"][i % 3], "grade": ["G5", "G6", "G7"][i % 3], "team": ["Backend", "Data", "Platform"][i % 3], "manager_id": f"MGR-{1+i%4:03d}", "join_date": f"202{2+i%4}-0{1+i%9}-15", "weekly_hours": 6 if i < 3 else [3, 4.5, 6, 7.5][i % 4]})
    # Named assignment cases use the stable IDs from the blueprint.
    byid = {x["employee_id"]: x for x in employees}
    for eid, journey in (("EMP-1001", "onboarding"), ("EMP-2001", "promotion"), ("EMP-3001", "poc")):
        byid[eid]["journey"] = journey
        byid[eid]["weekly_hours"] = 6
    write_csv(raw / "profiles/employees.csv", employees, list(employees[0]))

    skills = ["Java", "Spring", "REST APIs", "SQL", "Testing", "Docker", "Kubernetes", "AWS", "Azure", "Python", "Data Modeling", "Spark", "Kafka", "Streaming", "System Design", "Mentoring", "Communication", "Security", "CI/CD", "Observability"]
    # 35 modules, each dependent on earlier modules; chains reach depth 3.
    modules = []
    for i in range(35):
        family = ["backend", "cloud", "data", "streaming", "testing", "leadership", "communication"][i % 7]
        prereqs = [] if i < 7 else [f"M{i-6:02d}"]
        if i >= 21: prereqs.append(f"M{i-13:02d}")
        modules.append({"module_id": f"M{i+1:02d}", "title": f"{family.title()} Practice {i+1:02d}", "skills": skills[i % len(skills)], "level": 1 + i % 5, "hours": 2 + i % 5, "prerequisites": ";".join(prereqs), "tracks": "onboarding;promotion;poc", "version": "v1"})
    write_csv(raw / "catalogues/modules.csv", modules, ["module_id", "title", "skills", "level", "hours", "prerequisites", "tracks", "version"])
    families = sorted({m["title"].split()[0].lower() for m in modules})
    rubrics = [{"family": fam, "version": "v1", "hands_on_task": f"Complete a {fam} implementation and explain trade-offs", "criteria": [{"name": "correctness", "weight": 0.6}, {"name": "explanation", "weight": 0.4}], "pass_threshold": 0.7, "reviewer_role": "SME assessor"} for fam in families]
    write_json(raw / "catalogues/rubric_templates.json", rubrics)

    for i, emp in enumerate(employees[:3]):
        eid = emp["employee_id"]
        (raw / f"profiles/resumes/{eid}.txt").parent.mkdir(parents=True, exist_ok=True)
        resume_skills = "Java, Spring, REST APIs, SQL, testing" if i != 2 else "Java, Spring, SQL"
        (raw / f"profiles/resumes/{eid}.txt").write_text(f"{emp['name']} has worked on {resume_skills}. Enjoys building reliable services and learning with a team.\n", encoding="utf-8")
        feedback = {"employee_id": eid, "observed_at": "2026-11-20", "positives": ["debugging", "team collaboration"], "improvement_areas": [{"skill": "automated testing", "severity": 2}], "ratings": {"Java": 4, "Testing": 3}, "verdict": "Proceed"}
        write_json(raw / f"profiles/interview_feedback/{eid}.json", feedback)
        notes = ("The release handoff happens in a shared channel, the old batch job needs a manual restart, "
                 "the support team prefers a short morning update, and the finance export is checked by hand. "
                 "The JD says deployments are fully automated, but this team still restarts the legacy job manually.")
        note_path = raw / f"profiles/week1_notes/{eid}.txt"
        note_path.parent.mkdir(parents=True, exist_ok=True)
        note_path.write_text(notes + "\n", encoding="utf-8")

    # Versioned JDs with explicit competency matrix and weighted skills.
    for version, date in ((1, "2024-01-01"), (2, "2025-01-01"), (3, "2026-01-01")):
        write_json(raw / f"profiles/jds/JD-BACKEND_v{version}.json", {"role_id": "JD-BACKEND", "version": f"v{version}", "effective_date": date, "responsibilities": ["Build Java services", "Review production changes", "Support service handoffs"], "skills": [{"skill": x, "required_level": 3 + (version == 3)} for x in ["Java", "Spring", "Testing"]], "competency_matrix": {"Java": 4, "System Design": 3, "Communication": 2}})
    write_json(raw / "profiles/jds/JD-LEAD_v3.json", {"role_id": "JD-LEAD", "version": "v3", "effective_date": "2026-01-01", "responsibilities": ["Guide architecture", "Mentor engineers", "Coordinate delivery"], "skills": [{"skill": x, "required_level": 4} for x in ["System Design", "Mentoring", "Communication"]], "competency_matrix": {"System Design": 4, "Mentoring": 4, "Communication": 4}})

    for year in (2024, 2025, 2026):
        write_json(raw / f"profiles/appraisals/EMP-2001_{year}.json", {"employee_id": "EMP-2001", "observed_at": f"{year}-06-01", "competency_scores": {"System Design": 3 + (year == 2026), "Mentoring": 3, "Communication": 3}, "strengths": ["delivery"], "improvements": ["delegation"]})
    write_json(raw / "profiles/feedback_360/EMP-2001.json", {"employee_id": "EMP-2001", "observed_at": "2026-06-01", "reviewers": [{"reviewer_id": f"R{i}", "theme": "mentoring", "rating": 3 if i < 4 else 2} for i in range(1, 6)]})
    (raw / "profiles/poc_briefs/POC-3001.md").parent.mkdir(parents=True, exist_ok=True)
    (raw / "profiles/poc_briefs/POC-3001.md").write_text("# Event streaming proof of concept\n\nEMP-3001 will build a four-week Java service using Kafka, schema registry, consumer groups, and observability. Demo is 2027-01-08. Deliver a working event replay and explain failure recovery.\n", encoding="utf-8")

    # Defect-specific records, each isolated for gate demonstrations.
    for n, defect in enumerate(["missing_jd_version", "pii", "contradictory", "stale_jd_missing_schedule", "missing_required_invalid_enum"], 9001):
        eid = f"EMP-{n}"
        p = raw / f"profiles/malformed/{eid}.json"
        value: dict[str, Any] = {"employee_id": eid, "jd_version": "v3", "verdict": "Proceed", "ratings": {"Java": 3}, "join_date": "2026-01-01", "journey": "onboarding"}
        if n == 9001: value.pop("jd_version")
        if n == 9002: value["resume"] = "Aadhaar 2345 6789 0123 PAN ABCDE1234F phone 9876543210 email fake@example.test"
        if n == 9003: value.update(verdict="Reject", ratings={"Java": 5}, join_date="2027-01-01")
        if n == 9004: value.update(jd_version="v1", missing_schedule=True)
        if n == 9005: value.update(journey="unknown", ratings=None); value.pop("employee_id")
        write_json(p, value)
    write_json(raw / "profiles/malformed/EMP-9999.json", {"employee_id": "EMP-9999", "jd_version": "v0", "journey": "bogus", "email": "fake@example.test", "join_date": "2027-01-01"})

    leave = [{"employee_id": e["employee_id"], "shift_pattern": e["shift_pattern"], "weekly_hours": e["weekly_hours"], "approved_leave_start": "2027-02-01" if i % 5 == 0 and i >= 3 else "", "approved_leave_end": "2027-02-07" if i % 5 == 0 and i >= 3 else ""} for i,e in enumerate(employees)]
    write_csv(raw / "schedule/leave_shift_feed.csv", leave, list(leave[0]))
    # Case 4 missing schedule is represented by absence from feed via special fixture path.
    calendar = [{"employee_id": e["employee_id"], "week_start": "2026-12-14", "available_hours": e["weekly_hours"], "event_type": "regular"} for e in employees]
    calendar += [{"employee_id": "EMP-1001", "week_start": "2027-01-04", "available_hours": 2, "event_type": "release_crunch"}, {"employee_id": "EMP-3001", "week_start": "2027-01-04", "available_hours": 1.5, "event_type": "poc_demo"}]
    write_csv(raw / "schedule/calendar_events.csv", calendar, list(calendar[0]))
    events = {
        "EV-RELEASE-1001": {"event_id": "EV-RELEASE-1001", "idempotency_key": "release-1001-v1", "employee_id": "EMP-1001", "event_type": "RELEASE_CRUNCH", "starts_at": "2027-01-04", "ends_at": "2027-01-17", "capacity_hours": 2},
        "EV-LEAVE-2001": {"event_id": "EV-LEAVE-2001", "idempotency_key": "leave-2001-v1", "employee_id": "EMP-2001", "event_type": "LEAVE_APPROVED", "starts_at": "2027-01-04", "ends_at": "2027-01-31", "capacity_hours": 1.5},
        "EV-POC-3001": {"event_id": "EV-POC-3001", "idempotency_key": "poc-3001-v1", "employee_id": "EMP-3001", "event_type": "POC_DEMO_MOVED", "starts_at": "2027-01-08", "ends_at": "2027-01-08", "deadline": "2027-01-08"}}
    for key, value in events.items(): write_json(raw / f"schedule/events/{key}.json", value)
    for folder, suffix, text in [("transcripts", ".txt", "The team uses a morning handoff and checks the release dashboard."), ("kt_docs", ".md", "# Knowledge transfer\n\nKafka consumer offsets must be monitored."), ("meeting_notes", ".md", "# Planning notes\n\nThe demo should include replay and recovery.")]:
        d = raw / f"adhoc/{folder}"; d.mkdir(parents=True, exist_ok=True)
        for eid in ("EMP-1001", "EMP-2001", "EMP-3001"):
            (d / f"{eid}{suffix}").write_text(f"Source for {eid}: {text}\n", encoding="utf-8")

    write_csv(labels / "promotion_outcomes.csv", [{"employee_id": "EMP-2001", "observed_at": "2027-06-01", "promotion_outcome": "promoted"}], ["employee_id", "observed_at", "promotion_outcome"])
    write_csv(labels / "post_training_scores.csv", [{"employee_id": e, "observed_at": "2027-03-01", "skill": "Java", "score": 0.82} for e in ("EMP-1001", "EMP-2001", "EMP-3001")], ["employee_id", "observed_at", "skill", "score"])
    write_json(labels / "expected_gaps.json", {"EMP-1001": ["Testing", "System Design", "Communication"], "EMP-2001": ["Mentoring", "Communication"], "EMP-3001": ["Kafka", "Streaming", "Observability"]})
    (root / "config").mkdir(exist_ok=True)
    taxonomy = "resume_mentioned_baseline_level: 3\nskills:\n" + "".join(f"  {json.dumps(s)}: [{json.dumps(s.lower())}]\n" for s in skills)
    (root / "config/skills_taxonomy.yaml").write_text(taxonomy, encoding="utf-8")
    # Manifest includes raw and labels, with labels explicitly segregated.
    entries = []
    for base in (raw, labels):
        for path in sorted(p for p in base.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256"):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append(f"{digest}  {path.relative_to(root).as_posix()}")
    (raw / "MANIFEST.sha256").write_text("\n".join(entries) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate()
