"""DuckDB OLAP initializer following the frozen specification."""
from pathlib import Path
from ldpipe.config import OLAP
DDL=["CREATE TABLE IF NOT EXISTS dim_employee(employee_id VARCHAR PRIMARY KEY, journey VARCHAR, shift_pattern VARCHAR, cohort VARCHAR)","CREATE TABLE IF NOT EXISTS dim_role(role_id VARCHAR, version VARCHAR, effective_date DATE, PRIMARY KEY(role_id,version))","CREATE TABLE IF NOT EXISTS fact_evidence(record_id VARCHAR PRIMARY KEY, employee_id VARCHAR, role_id VARCHAR, source_id VARCHAR, evidence_type VARCHAR, observed_at DATE, as_of DATE, score DOUBLE, purpose_tag VARCHAR)","CREATE TABLE IF NOT EXISTS fact_module(module_id VARCHAR PRIMARY KEY, version VARCHAR, duration_hours DOUBLE, prerequisites_json JSON, skills_json JSON)","CREATE TABLE IF NOT EXISTS feature_history(employee_id VARCHAR, as_of DATE, feature_name VARCHAR, value DOUBLE, registry_version VARCHAR, dataset_hash VARCHAR, PRIMARY KEY(employee_id,as_of,feature_name))","CREATE TABLE IF NOT EXISTS dq_metrics(run_id VARCHAR, rule_id VARCHAR, passed BIGINT, failed BIGINT, measured_at TIMESTAMP)","CREATE TABLE IF NOT EXISTS drift_metrics(run_id VARCHAR, signal VARCHAR, value DOUBLE, threshold DOUBLE, action VARCHAR, measured_at TIMESTAMP)","CREATE TABLE IF NOT EXISTS fairness_metrics(run_id VARCHAR, feature_name VARCHAR, group_name VARCHAR, group_value VARCHAR, metric_value DOUBLE, measured_at TIMESTAMP)"]
def init_db(path:Path=OLAP)->None:
    try: import duckdb
    except ImportError as exc: raise RuntimeError('Install duckdb to initialize OLAP') from exc
    path.parent.mkdir(parents=True,exist_ok=True); con=duckdb.connect(str(path))
    try:
        for sql in DDL: con.execute(sql)
    finally: con.close()
