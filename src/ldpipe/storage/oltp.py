"""SQLite OLTP initializer and simple query API."""
import sqlite3
from pathlib import Path
from ldpipe.config import OLTP
DDL="""
CREATE TABLE IF NOT EXISTS employees(employee_id TEXT PRIMARY KEY, journey TEXT NOT NULL, role_id TEXT, status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plans(plan_id TEXT PRIMARY KEY, employee_id TEXT NOT NULL REFERENCES employees, version INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('DRAFT','APPROVED','REJECTED','AT_RISK')), as_of TEXT NOT NULL, dataset_hash TEXT NOT NULL, feature_version TEXT NOT NULL, rules_version TEXT NOT NULL, scoring_version TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(employee_id,version));
CREATE TABLE IF NOT EXISTS plan_modules(plan_id TEXT NOT NULL REFERENCES plans, module_id TEXT NOT NULL, ordinal INTEGER NOT NULL, start_date TEXT, end_date TEXT, why TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY(plan_id,module_id));
CREATE TABLE IF NOT EXISTS evaluations(evaluation_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES plans, module_id TEXT NOT NULL, rubric_json TEXT NOT NULL, result_json TEXT, reviewer_id TEXT, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plan_versions(employee_id TEXT NOT NULL, version INTEGER NOT NULL, plan_id TEXT NOT NULL REFERENCES plans, parent_version INTEGER, content_hash TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(employee_id,version));
CREATE TABLE IF NOT EXISTS timeline_diffs(diff_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES plans, from_version INTEGER NOT NULL, to_version INTEGER NOT NULL, event_id TEXT NOT NULL, diff_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE, employee_id TEXT NOT NULL, event_type TEXT NOT NULL, payload_json TEXT NOT NULL, occurred_at TEXT NOT NULL, processed_at TEXT, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS approvals(approval_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES plans, reviewer_id TEXT NOT NULL, reviewer_role TEXT NOT NULL, action TEXT NOT NULL, note TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_log(audit_id INTEGER PRIMARY KEY, ts TEXT NOT NULL, stage TEXT NOT NULL, run_id TEXT NOT NULL, record_id TEXT, event TEXT NOT NULL, status TEXT NOT NULL, duration_ms INTEGER NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine(record_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, reason_codes_json TEXT NOT NULL, rule_version TEXT NOT NULL, payload_path TEXT NOT NULL, quarantined_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS online_features(employee_id TEXT NOT NULL, as_of TEXT NOT NULL, feature_name TEXT NOT NULL, value REAL NOT NULL, registry_version TEXT NOT NULL, dataset_hash TEXT NOT NULL, PRIMARY KEY(employee_id,as_of,feature_name));
"""
def init_db(path:Path=OLTP)->None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as con:
        con.execute('PRAGMA foreign_keys=ON'); con.executescript(DDL)
def execute(sql:str,params:tuple=(),path:Path=OLTP):
    with sqlite3.connect(path) as con: return con.execute(sql,params).fetchall()
