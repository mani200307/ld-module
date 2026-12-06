# Technical Specification — ldpipe

**Status:** Contract for Prompts 3–11 · **Schema version:** `1.0.0` · **As-of date for synthetic fixtures:** `2026-12-14`

This document freezes the prototype interfaces, schemas, formulas and safety behavior. A schema, table or path change requires an update here in the same change. The pipeline uses Python 3.11, pandas/pyarrow, Pydantic v2, DuckDB, SQLite, ChromaDB, PyYAML and Streamlit. Runtime is local and offline; rules/taxonomy extraction and deterministic scoring are the default.

## 1. System overview and run modes

```mermaid
flowchart LR
  S[Profiles, catalogues, schedule, ad-hoc] --> A[Ingestion adapters]
  A --> B[Bronze files + SHA-256 manifest]
  B --> G{Quality + privacy gate}
  G -->|pass, mask| V[Silver Parquet]
  G -->|block| Q[Quarantine + reason codes]
  V --> D[DuckDB OLAP]
  V --> C[ChromaDB: JD, rubric, PoC guide]
  D --> F[Shared feature transforms]
  F -->|offline| D
  F -->|online| O[(SQLite online features)]
  D --> P[Plan + rubric engine]
  C --> P
  O --> P
  P --> T[Schedule engine]
  T --> L[(SQLite OLTP: plans, events, approvals)]
  L --> U[Prompt 10 review console]
  L --> H[Employee and manager Learning Hub]
  X[Orchestration, versions, logs, monitoring] -. covers .-> A
  X -. covers .-> U
  X -. shared services .-> H
```

```mermaid
sequenceDiagram
  participant Clock as Scheduler
  participant Pipe as Pipeline
  participant Stores as Bronze/Gate/Silver/OLAP/Vector
  participant Engine as Features/Plan
  participant DB as SQLite
  participant Human as Reviewer
  Clock->>Pipe: Batch: all feeds / cohort
  Pipe->>Stores: ingest, validate, mask, load
  Pipe->>Engine: features and draft plans
  Engine->>DB: plans, rubrics, manifest lineage
  Human->>DB: review and approval action
```

```mermaid
sequenceDiagram
  participant UI as Streamlit/API
  participant Pipe as Pipeline
  participant Gate as Quality Gate
  participant Engine as Feature/Plan Engine
  participant DB as SQLite
  UI->>Pipe: On-demand employee_id + as_of
  Pipe->>Gate: ingest selected synthetic record
  Gate-->>Pipe: masked Silver or quarantine
  Pipe->>Engine: gated record only
  Engine->>DB: DRAFT plan + rubric + versions
  UI->>DB: reviewer reads and records decision
```

```mermaid
sequenceDiagram
  participant Source as Event producer
  participant Listener as SQLite poller
  participant Scheduler as Schedule engine
  participant DB as SQLite OLTP
  participant Human as Manager/L&D
  Source->>Listener: insert event with idempotency_key
  Listener->>Scheduler: unseen event + active timeline
  Scheduler->>Scheduler: recalculate; verify invariants
  Scheduler->>DB: new version + diff or AT_RISK options
  Human->>DB: accept/reject; audit action
```

## 2. Raw data contracts

All files are UTF-8 JSON (`.json`) unless noted; one object per file, dates ISO `YYYY-MM-DD`, timestamps ISO 8601 UTC. Paths are relative to repository root. Required fields are mandatory; optional fields may be null. IDs are synthetic strings. Free text is never logged and is masked before Silver.

| Record / path | Required fields and types | Optional fields and types | Example (abbreviated) |
|---|---|---|---|
| Resume `data/raw/profiles/resume_<id>.json` | `employee_id:str`, `as_of:date`, `skills:list[{skill:str,level:int}]`, `experience_years:number` | `roles:list[str]`, `education:list[str]`, `text:str` | `{"employee_id":"EMP-1001","as_of":"2026-12-14","skills":[{"skill":"Python","level":2}],"experience_years":1.0}` |
| JD + matrix `data/raw/profiles/jd_<role>_<version>.json` | `role_id:str`, `version:str`, `effective_date:date`, `responsibilities:list[str]`, `skills:list[{skill:str,required_level:int}]` | `expiry_date:date`, `text:str` | `{"role_id":"ENG-1","version":"v2","effective_date":"2026-01-01","responsibilities":["Build APIs"],"skills":[{"skill":"Python","required_level":3}]}` |
| Interview `data/raw/profiles/interview_<id>.json` | `employee_id:str`, `observed_at:date`, `strengths:list[str]`, `improvements:list[str]` | `scores:dict[str,number]`, `text:str` | `{"employee_id":"EMP-1001","observed_at":"2026-11-01","strengths":["debugging"],"improvements":["testing"]}` |
| Week-1 notes `data/raw/profiles/unsaid_<id>.json` | `employee_id:str`, `observed_at:date`, `text:str`, `jd_version:str` | `source_id:str` | `{"employee_id":"EMP-1001","observed_at":"2026-12-14","text":"Own legacy handoff","jd_version":"v2"}` |
| Appraisal `data/raw/profiles/appraisal_<id>_<date>.json` | `employee_id:str`, `observed_at:date`, `competency_scores:dict[str,number]` | `strengths:list[str]`, `improvements:list[str]`, `text:str` | `{"employee_id":"EMP-2001","observed_at":"2026-06-01","competency_scores":{"design":3}}` |
| 360 feedback `data/raw/profiles/feedback360_<id>_<date>.json` | `employee_id:str`, `observed_at:date`, `themes:list[str]` | `scores:dict[str,number]`, `text:str` | `{"employee_id":"EMP-2001","observed_at":"2026-06-01","themes":["mentoring"]}` |
| PoC brief `data/raw/profiles/poc_<id>.json` | `employee_id:str`, `assignment_id:str`, `created_at:date`, `target_stack:list[str]`, `deadline:date`, `text:str` | `current_stack:list[str]`, `demo_date:date` | `{"employee_id":"EMP-3001","assignment_id":"POC-1","created_at":"2026-12-01","target_stack":["Kafka"],"deadline":"2027-01-08","text":"Build streaming demo"}` |
| Module catalogue `data/raw/catalogues/modules.json` | `modules:list[{module_id:str,title:str,skills:list[str],duration_hours:number,prerequisites:list[str],version:str}]` | `description:str` | `{"module_id":"M01","title":"Python APIs","skills":["Python"],"duration_hours":4,"prerequisites":[],"version":"v1"}` |
| Rubric templates `data/raw/catalogues/rubrics.json` | `rubrics:list[{rubric_id:str,module_id:str,version:str,task:str,criteria:list[{name:str,weight:number}],pass_threshold:number,reviewer_role:str}]` | `evidence_required:list[str]` | `{"rubric_id":"R01","module_id":"M01","version":"v1","task":"Build API","criteria":[{"name":"correctness","weight":1}],"pass_threshold":0.7,"reviewer_role":"SME"}` |
| HRMS leave/shift `data/raw/schedule/hrms_<id>.json` | `employee_id:str`, `as_of:date`, `shift_pattern:str`, `approved_leave:list[{start:date,end:date}]` | `weekly_hours:number` | `{"employee_id":"EMP-3001","as_of":"2026-12-14","shift_pattern":"rotational","approved_leave":[]}` |
| Calendar/sprint `data/raw/schedule/calendar_<id>.json` | `employee_id:str`, `week_start:date`, `available_hours:number` | `blocked_windows:list[{start:date,end:date,reason_code:str}]`, `sprint_load:number` | `{"employee_id":"EMP-1001","week_start":"2026-12-14","available_hours":6}` |
| Release/PoC events `data/raw/schedule/events.json` | `events:list[{event_id:str,employee_id:str,event_type:str,starts_at:date,ends_at:date}]` | `capacity_hours:number`, `deadline:date` | `{"event_id":"EV-1","employee_id":"EMP-1001","event_type":"RELEASE_CRUNCH","starts_at":"2027-01-01","ends_at":"2027-01-14"}` |
| Transcript `data/raw/adhoc/transcript_<id>.json` | `source_id:str`, `employee_id:str`, `doc_version:str`, `created_at:date`, `text:str` | `title:str` | `{"source_id":"SRC-1","employee_id":"EMP-1001","doc_version":"v1","created_at":"2026-12-14","text":"Use legacy batch handoff"}` |
| KT doc `data/raw/adhoc/kt_<id>.json` | same common document fields | `title:str`, `topic:str` | `{"source_id":"SRC-2","employee_id":"EMP-3001","doc_version":"v1","created_at":"2026-12-14","text":"Kafka offsets..."}` |
| Meeting note `data/raw/adhoc/meeting_<id>.json` | same common document fields | `title:str`, `topic:str` | `{"source_id":"SRC-3","employee_id":"EMP-2001","doc_version":"v1","created_at":"2026-12-14","text":"Design review..."}` |

Outcome labels are isolated at `data/labels/expected_gaps.json` and `data/labels/outcomes.json`; they are evaluation-only and are never joined into feature inputs.

## 3. Storage design

### Bronze and manifest

`data/bronze/<category>/<source_id>_<sha256>.<ext>` is immutable. `data/bronze/manifest.json` is an array of `{source_id:string,source_path:string,bronze_path:string,ingested_at:string,sha256:string,schema_version:string,record_count:int}`. Duplicate `(source_id,sha256)` is a no-op. No edits or masking occur in Bronze.

### Silver Parquet tables

Files under `data/silver/`; all include `record_id:string`, `source_id:string`, `source_version:string`, `as_of:date`, `ingested_at:timestamp[UTC]`, `purpose_tag:string`, `retention_until:date`. PII columns are masked strings or omitted.

| Table/file | Additional columns and types |
|---|---|
| `employees.parquet` | `employee_id:string`, `journey:string`, `skills:list<struct<skill:string,level:int>>`, `experience_years:float64` |
| `roles.parquet` | `role_id:string`, `version:string`, `responsibilities:list<string>`, `skills:list<struct<skill:string,required_level:int>>` |
| `feedback.parquet` | `employee_id:string`, `kind:string`, `observed_at:date`, `strengths:list<string>`, `improvements:list<string>`, `competency_scores:map<string,float64>`, `text_masked:string` |
| `documents.parquet` | `employee_id:string`, `doc_type:string`, `text_masked:string`, `items:list<struct<item:string,relation:string,source_id:string,doc_version:string,span:string,extractor_version:string,confidence:float64>>` |
| `gate_records.parquet` | `employee_id:string`, `journey:string`, `jd_version:string`, `observed_skills:list<string>`, `current_skills:map<string,float64>` (feature proxy only; not a proficiency assessment), `skill_ratings:map<string,float64>`, `required_skills:map<string,float64>`, `competency_matrix:map<string,float64>`, `current_levels:map<string,float64>`, `target_levels:map<string,float64>`, `improvement_areas:list<struct<skill:string,severity:float64>>`, `skill_evidence:list<struct<skill:string,source_type:string,level:float64,level_basis:string>>`, `source_files:list<struct<source_type:string,source_id:string,path:string,sha256:string,observed_at:string,used_for:string>>`, `current_stack:list<string>`, `target_stack:list<string>`, `required_learning_hours:float64`, `days_until_deadline:int64`, schedule inputs and gate results |
| `modules.parquet` | `module_id:string`, `title:string`, `skills:list<string>`, `duration_hours:float64`, `prerequisites:list<string>`, `version:string` |
| `rubrics.parquet` | `rubric_id:string`, `module_id:string`, `version:string`, `task:string`, `criteria:list<struct<name:string,weight:float64>>`, `pass_threshold:float64`, `reviewer_role:string`, `evidence_required:list<string>` |
| `capacity.parquet` | `employee_id:string`, `week_start:date`, `available_hours:float64`, `shift_pattern:string`, `leave_hours:float64`, `high_load:bool` |

### DuckDB (`data/olap/ldpipe.duckdb`) DDL

```sql
CREATE TABLE dim_employee(employee_id VARCHAR PRIMARY KEY, journey VARCHAR, shift_pattern VARCHAR, cohort VARCHAR);
CREATE TABLE dim_role(role_id VARCHAR, version VARCHAR, effective_date DATE, PRIMARY KEY(role_id,version));
CREATE TABLE fact_evidence(record_id VARCHAR PRIMARY KEY, employee_id VARCHAR, role_id VARCHAR, source_id VARCHAR, evidence_type VARCHAR, observed_at DATE, as_of DATE, score DOUBLE, purpose_tag VARCHAR);
CREATE TABLE fact_module(module_id VARCHAR PRIMARY KEY, version VARCHAR, duration_hours DOUBLE, prerequisites_json JSON, skills_json JSON);
CREATE TABLE feature_history(employee_id VARCHAR, as_of DATE, feature_name VARCHAR, value DOUBLE, registry_version VARCHAR, dataset_hash VARCHAR, PRIMARY KEY(employee_id,as_of,feature_name));
CREATE TABLE dq_metrics(run_id VARCHAR, rule_id VARCHAR, passed BIGINT, failed BIGINT, measured_at TIMESTAMP);
CREATE TABLE drift_metrics(run_id VARCHAR, signal VARCHAR, value DOUBLE, threshold DOUBLE, action VARCHAR, measured_at TIMESTAMP);
CREATE TABLE fairness_metrics(run_id VARCHAR, feature_name VARCHAR, group_name VARCHAR, group_value VARCHAR, metric_value DOUBLE, measured_at TIMESTAMP);
```

### ChromaDB

Persistent directory `data/vector/chroma/`; collections `jd_chunks`, `rubric_chunks`, `poc_guide_chunks`, `module_chunks` (added for Prompt 7 candidate retrieval). Document is masked chunk text; metadata fields: `source_id:str`, `source_type:str`, `employee_id:str|null` (null for shared catalogue), `role_id:str|null`, `version:str`, `effective_date:str`, `chunk_index:int`, `purpose_tag:str`, `extractor_version:str`. Interview notes, appraisals and 360 feedback are prohibited from vectors. Embeddings use local `all-MiniLM-L6-v2`; deterministic TF-IDF is fallback behind the same adapter.

### SQLite (`data/oltp/ldpipe.sqlite`) DDL

All tables use UTC ISO timestamps as `TEXT`; JSON payloads are compact JSON text. Foreign keys are enabled.

```sql
CREATE TABLE employees(employee_id TEXT PRIMARY KEY, journey TEXT NOT NULL, role_id TEXT, status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE plans(plan_id TEXT PRIMARY KEY, employee_id TEXT NOT NULL REFERENCES employees, version INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('DRAFT','APPROVED','REJECTED','AT_RISK')), as_of TEXT NOT NULL, dataset_hash TEXT NOT NULL, feature_version TEXT NOT NULL, rules_version TEXT NOT NULL, scoring_version TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(employee_id,version));
CREATE TABLE plan_modules(plan_id TEXT NOT NULL REFERENCES plans, module_id TEXT NOT NULL, ordinal INTEGER NOT NULL, start_date TEXT, end_date TEXT, why TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY(plan_id,module_id));
CREATE TABLE evaluations(evaluation_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES plans, module_id TEXT NOT NULL, rubric_json TEXT NOT NULL, result_json TEXT, reviewer_id TEXT, status TEXT NOT NULL);
CREATE TABLE plan_versions(employee_id TEXT NOT NULL, version INTEGER NOT NULL, plan_id TEXT NOT NULL REFERENCES plans, parent_version INTEGER, content_hash TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(employee_id,version));
CREATE TABLE timeline_diffs(diff_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES plans, from_version INTEGER NOT NULL, to_version INTEGER NOT NULL, event_id TEXT NOT NULL, diff_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE events(event_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE, employee_id TEXT NOT NULL, event_type TEXT NOT NULL, payload_json TEXT NOT NULL, occurred_at TEXT NOT NULL, processed_at TEXT, status TEXT NOT NULL);
CREATE TABLE approvals(approval_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES plans, reviewer_id TEXT NOT NULL, reviewer_role TEXT NOT NULL, action TEXT NOT NULL, note TEXT, created_at TEXT NOT NULL);
CREATE TABLE audit_log(audit_id INTEGER PRIMARY KEY, ts TEXT NOT NULL, stage TEXT NOT NULL, run_id TEXT NOT NULL, record_id TEXT, event TEXT NOT NULL, status TEXT NOT NULL, duration_ms INTEGER NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE quarantine(record_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, reason_codes_json TEXT NOT NULL, rule_version TEXT NOT NULL, payload_path TEXT NOT NULL, quarantined_at TEXT NOT NULL);
CREATE TABLE online_features(employee_id TEXT NOT NULL, as_of TEXT NOT NULL, feature_name TEXT NOT NULL, value REAL NOT NULL, registry_version TEXT NOT NULL, dataset_hash TEXT NOT NULL, PRIMARY KEY(employee_id,as_of,feature_name));
```

## 4. Ingestion and audit

Flows: profile feeds (resume/JD/feedback/notes/brief) → `profiles` adapter; modules/rubrics → `catalogues` adapter; HRMS/calendar/sprint/events → `schedule` adapter; transcripts/KT/meeting notes → `adhoc` adapter. Every adapter writes Bronze first, records its manifest entry, then emits a typed record to the gate.

Interface: `read(source_path: Path) -> Iterable[RawRecord]`; `RawRecord` has `source_id:str`, `category:str`, `payload:dict[str,object]`, `source_version:str`. Retry at most 3 total attempts with delays 0.25s, 0.5s before retries; retry `TimeoutError`, `ConnectionError`, and transient SQLite busy/locked errors only. Schema, permission and parsing errors are not retried. Idempotency key is SHA-256 of `category + source_id + canonical_json(payload)`. Writes use temp file + atomic rename or a DB transaction. Record errors route to quarantine; stage errors stop downstream stages.

Audit JSONL `outputs/logs/<run_id>.jsonl` and SQLite `audit_log` fields: `{ts,stage,run_id,record_id,event,status,duration_ms,details}`. `details` may contain counts, rule IDs, hashes and error class, never raw text, PII, or full payload.

## 5. Unstructured parsing and provenance

Parser version `rules-v1` splits text into sentence/paragraph spans, normalizes whitespace, and matches terms from `config/skills_taxonomy.yaml`. Taxonomy maps canonical skill names to aliases and responsibility/tool terms. For every extracted item store `{item:str,item_type:str,source_id:str,doc_version:str,span:str,extractor_version:str,confidence:float}`. Confidence is deterministic: exact canonical/alias match `0.95`, token-normalized phrase match `0.80`, no match omitted. Reconcile normalized item with formal JD/current assignment: `covered` if equivalent skill/responsibility exists; `new_unsaid` if absent; `conflicting` if explicit formal statement contradicts it. Unsaid notes use current JD; PoC/adhoc docs use assignment brief. Conflicts are surfaced, never silently resolved. Human review is required for low-confidence or conflicting items.

## 6. Quality gates

`BLOCK` prevents Silver/features/plans; `WARN` permits only the specified flagged fallback. PII detection is performed before any log or Silver write.

| rule_id | Check | Severity | Action | Fallback route |
|---|---|---|---|---|
| Q_SCHEMA | Pydantic schema/type validation | block | quarantine | Fix source and re-ingest new version |
| Q_REQUIRED | Required field absent/empty | block | quarantine | Quarantine with missing field list |
| Q_ENUM | Unsupported journey/event enum | block | quarantine | Correct enum and re-ingest |
| Q_JD_STALE | JD not effective/current | warn | fallback | Select latest effective JD; flag plan lineage |
| Q_RUBRIC_STALE | Rubric template version outdated | warn | fallback | Select latest compatible rubric; flag plan |
| Q_FEEDBACK_CONFLICT | Sharp contradictory feedback scores/themes | warn | fallback | Keep both with conflict flag; require reviewer, no automatic score aggregation |
| Q_SCHEDULE_MISSING | HRMS/calendar feed absent | warn | fallback | Use configured default 6h/week; mark capacity as assumed |
| Q_PII | Aadhaar/PAN/phone/email/address detected | warn | mask | Mask before Silver; forbidden identity field causes quarantine |
| Q_CONTRADICT | Contradictory dates, levels or target/current stack | block | quarantine | Correct at source; retain reason code |
| Q_DUPLICATE | Same source/version/hash already ingested | warn | fallback | Idempotent no-op, reuse prior result |
| Q_LOW_CONF | Extractor confidence below 0.80 | warn | fallback | Exclude from automated feature; queue human confirmation |
| Q_PREREQ | Missing/cyclic module prerequisite | block | quarantine | Catalogue correction required |

## 7. Privacy, governance and RBAC

PII patterns: Aadhaar `\b\d{4}[ -]?\d{4}[ -]?\d{4}\b`; PAN `\b[A-Z]{5}\d{4}[A-Z]\b`; India phone `(?<!\d)(?:\+91[- ]?)?[6-9]\d{9}(?!\d)`; email RFC-like local/domain pattern; address detector flags configured address labels (`address`, `street`, `PIN code`) and masks the value through line end. Replace with `[AADHAAR]`, `[PAN]`, `[PHONE]`, `[EMAIL]`, `[ADDRESS]`; only synthetic raw strings remain in Bronze. Scans run against Silver/OLAP/vector/log exports.

RBAC: `employee`, `manager`, `ld_partner`, `sme_assessor`, `promotion_committee`, `admin`. `own` means own/assigned records only; `aggregate` means de-identified cohort counts.

| Data class | Employee | Manager | L&D | SME | Promotion committee | Admin |
|---|---|---|---|---|---|---|
| Interview notes | own masked summary | assigned, limited | assigned, limited | no | committee workflow only | audited break-glass |
| Promotion committee inputs | no | no by default | no by default | no | assigned case | audited break-glass |
| Calendar details | own availability | assigned availability only | capacity windows | no | no | audited break-glass |
| Appraisals | own permitted summary | assigned | assigned, purpose-limited | no | assigned case | audited break-glass |
| Plans | own | assigned | assigned | assigned rubric only | assigned development summary | all, audited |

All reads/writes carry purpose tags and role checks. Audit records capture actor, role, purpose, target, action and result; no source text. `erase_employee(employee_id)` removes employee-linked Silver, OLTP, online feature and vector records and tombstones immutable Bronze through a deletion manifest (physical deletion of raw Bronze permitted for erasure request); aggregate outputs are rebuilt without the person. Retention defaults: feedback 365 days, plans 730 days, audit 730 days; configurable in `config/retention.yaml`.

| DPDP principle / obligation | Prototype control | Location |
|---|---|---|
| Purpose limitation | Purpose tags and use-specific access checks | Gate, RBAC, SQLite |
| Data minimisation | Store availability windows; omit unnecessary identifiers | Adapters, Silver schema |
| Accuracy | Validation, versioning, conflict flags and correction route | Quality gate |
| Storage limitation | Retention dates and `erase_employee` workflow | `config/retention.yaml`, storage APIs |
| Security safeguards | Local stores, least privilege, masked downstream data | RBAC, PII module |
| Breach logging | Security/access events in audit log without sensitive content | `audit_log` |
| Access | Role-scoped views and audited reads | `quality/rbac.py` |
| Erasure | Employee-key deletion/tombstone and rebuild | `storage/oltp.py`, erasure service |

The DPDP Act 2023 includes an employment-related legitimate-use provision. Applicability and interpretation must be verified against course material or counsel; this prototype is not legal advice or a compliance certification.

## 8. Feature catalogue and API

Skill levels are integers 0–5. `required_level` comes from the active JD/assignment; current level is the latest permitted observation at or before `as_of`. `clamp01(x)=min(1,max(0,x))`. Empty denominators return `0` and set a `missing_source` quality flag.

| Feature | Journey / source | Exact formula | Type; as-of rule | Skew / leakage safeguard | Fairness note |
|---|---|---|---|---|---|
| `jd_skill_coverage` | All; resume/work history + JD | `sum(min(current_level,required_level) for required skills) / sum(required_level)` | float; evidence dates ≤ `as_of` | shared transform; reject outcome columns | no capacity/group fields |
| `jd_semantic_similarity` | All; resume/JD text | cosine of normalized TF-IDF vectors over masked text | float [0,1]; versions effective by `as_of` | fixed vectorizer implementation both paths; no future labels | no capacity/group fields |
| `interview_strength` | Onboarding; interview | `mean(valid strength scores)`; if only themes, `count(strength themes)/(count(strength)+count(improvement))` | float [0,1]; interview date ≤ `as_of` | same function; outcome denylist | interview quality only, not schedule |
| `improvement_severity` | Onboarding/promotion; interview/appraisal | `mean(1 - clamp01(score/5))` over improvement-tagged skills; theme-only uses `count(improvement themes)/max(1,total themes)` | float; observation ≤ `as_of` | no post-training score | no shift/leave inputs |
| `unsaid_responsibility_delta` | Onboarding; Week-1 notes + JD | `count(new_unsaid)+count(conflicting)` after reconciliation | int; notes/JD effective ≤ `as_of` | parser version recorded; no outcomes | no capacity inputs |
| `promotion_readiness_gap` | Promotion; target matrix + appraisal/360 | `mean(max(0,required_level-current_level))` over target competencies | float [0,5]; evidence ≤ `as_of` | deny future ratings/outcomes | shift/leave excluded |
| `stack_delta` | PoC; current + target stack | `count(target_tools - current_tools)` after taxonomy normalization | int; assignment created ≤ `as_of` | taxonomy version frozen | shift/leave excluded |
| `ramp_urgency` | PoC; deadline + assignment | `clamp01(required_learning_hours / max(1,days_until_deadline*weekly_available_hours/7))` | float; deadline known at `as_of` | no eventual PoC outcome | capacity affects timing only; not fitment |
| `weekly_available_hours` | All; HRMS/calendar | `max(0,min(configured_weekly_cap,calendar_available_hours - approved_leave_hours - blocked_work_hours))` | float; schedule snapshot ≤ `as_of` | same transform; schedule version | schedule-only; never score |
| `high_load_weeks` | All; release/calendar | count of next 8 weeks where `workload_hours > 0.8 * weekly_capacity_hours` | int; events known ≤ `as_of` | fixed 8-week horizon in config | schedule-only |
| `load_factor` | All; schedule | `mean(min(1,workload_hours/weekly_capacity_hours))` over next 4 weeks; zero capacity yields 1 | float [0,1]; events known ≤ `as_of` | shared formula | schedule-only |
| `prerequisite_depth` | All; module DAG | longest prerequisite path length to module; root=0 | int; catalogue version at `as_of` | deterministic DAG traversal | not a person score |
| `capacity_ratio` | All; schedule + selected plan | `weekly_available_hours / max(1,planned_learning_hours_per_week)` | float; schedule and plan version ≤ `as_of` | same transform, versioned plan | schedule-only; never fitment/readiness |

`src/ldpipe/features/registry.yaml` format:

```yaml
registry_version: "1.0.0"
features:
  jd_skill_coverage:
    dtype: float64
    journey: [onboarding, promotion, poc]
    source_tables: [employees, roles]
    transform: ldpipe.features.transforms.jd_skill_coverage
    as_of_required: true
    leakage_denylist: [promotion_outcome, post_training_score, final_rating_after_as_of]
```

API contract: `compute_features(employee_id: str, as_of: date, source_snapshot: FeatureInput) -> dict[str, float|int]`; `get_offline_features(employee_id: str, as_of: date) -> FeatureRow`; `get_online_features(employee_id: str, as_of: date) -> FeatureRow`. Both call `compute_features` from `src/ldpipe/features/transforms.py`; parity tolerance `1e-9`. Feature rows include `registry_version`, `dataset_hash`, `as_of`, `quality_flags`.

## 9. Skew, leakage and fairness controls

Skew: one pure transform module is used by DuckDB history and SQLite serving writers; parity test covers every registry feature and case at `1e-9`. Leakage: only source columns allowlisted by the feature input schema; deny `promotion_outcome`, `post_training_score`, `final_rating_after_as_of`, and any observation after `as_of`; test injects each forbidden field and expects `LeakageError`. Fairness: shift/leave fields feed capacity transforms only; paired records with equal skill evidence and different shift/leave must have identical fitment/readiness/relevance. The fairness report pairs every profile with each shift/leave label because raw roster group means are confounded by the deliberately different synthetic journeys and skills. Capacity can change dates only.

## 10. Plan engine

```text
gaps = journey_gap_features(employee, as_of)
candidates = vector_search(masked_target_text, top_k=10) UNION rule_match(gaps, module_catalogue)
score(module) = gap_weight(module,gaps) * relevance(module,gaps) * urgency(module,deadline)
select candidates with score > 0; recursively add prerequisites
ordered = stable_topological_sort(selected, tie_break=(-score,module_id))
timeline = capacity_schedule(ordered, weekly_available_hours, blocked_windows)
attach rubric template per module; create plan with status DRAFT and lineage
```

Onboarding emphasizes JD coverage, interview improvement and Week-1 deltas; promotion emphasizes target competency gaps and dated appraisal/360 evidence; PoC emphasizes stack delta, deadline urgency and time-boxed scope, moving unfeasible optional modules to a visible deferred list. Each derived gap stores a reason, evidence and source references. Resume mentions indicate exposure and are not treated as validated proficiency levels for plan gap assessment. Vector retrieval may rank modules that directly match a derived gap, but cannot add an unrelated skill; prerequisite modules are added recursively and identified as prerequisites. No final promotion/probation decision is produced. Persist to OLTP and export `outputs/plans/<employee_id>_v<version>.json` and `.md`. Stable tie-break and fixed scoring version ensure determinism.

## 11. Evaluation rubric model

Each `plan_modules` row has exactly one evaluation template containing `rubric_id:str`, `version:str`, `hands_on_task:str`, `criteria:list[{name:str,weight:float}]` (weights sum to 1 within `1e-9`), `pass_threshold:float` in `[0,1]`, `reviewer_role:str`, `reviewer_id:str|null`, `evidence_required:list[str]`, `checkpoint_date:date`. Reviewer signs off; the engine only drafts criteria and does not record a pass without human evidence/review.

## 12. Schedule engine

Event types: `LEAVE_APPROVED`, `RELEASE_CRUNCH`, `PROJECT_DEADLINE_SHIFT`, `POC_DEMO_MOVED`, `SHIFT_CHANGE`, `TRAVEL`, `CAPACITY_OVERRIDE`. Event fields: `event_id:str`, unique `idempotency_key:str`, `employee_id:str`, `event_type:str`, `occurred_at:timestamp`, `starts_at:date|null`, `ends_at:date|null`, `payload:object`, `actor_id:str`.

Algorithm: load active timeline and prior version; apply event to capacity/blocked windows; schedule incomplete modules in existing prerequisite order at earliest available capacity; place each checkpoint after its module; preserve completed modules; compare old/new and persist a new version + diff transactionally. Duplicate idempotency key returns prior result. What-if returns computed diff without writes.

Testable invariants: (1) every prerequisite ends no later than dependent module start; (2) no module overlaps a blocked window; (3) weekly scheduled hours never exceed available capacity; (4) checkpoint date is on/after module end; (5) completed module dates/status never change; (6) only incomplete modules move and movement minimizes total date displacement subject to (1)–(5); (7) infeasible deadline yields `AT_RISK` and at least two concrete options, never silent deletion; (8) rollback restores byte-identical timeline content; (9) duplicate event creates no extra version; (10) versions increase monotonically.

Diff JSON: `{diff_id,employee_id,plan_id,event_id,from_version,to_version,status,changes:[{module_id,field,old_value,new_value,reason}],at_risk_options:[{option,tradeoff}],created_at}`. Approval of a schedule change is a separate audited human action.

## 13. Versioning, orchestration and observability

`config/versions.yaml` versions `rules`, `taxonomy`, `feature_registry`, `scoring`, `prompts`, `schema`. Every run manifest at `outputs/runs/<run_id>/manifest.json` records `run_id`, `dataset_hash`, `config_hash`, `feature_registry_version`, `rules_version`, `scoring_version`, `prompt_version`, `code_commit`, and per-stage counts/status. Git tags `p<N>-done` identify milestones; plan rows store the versions above and hashes. Lineage query follows plan → feature row → dataset hash. Reproduction loads the manifest’s versions and compares canonical plan bytes.

DAG: `ingest → quality_gate → feature_store → plan_and_evaluation → schedule_event_listener`. Each stage logs start/end/failure with `{ts,stage,run_id,duration_ms,record_count,status,error_class}`. Transient failures retry up to 3 attempts; stage failure stops downstream work; record failures are quarantined. Writes are atomic via rename or transaction. `--from-stage` resumes a completed prior run; `--only-employee` scopes records. JSONL path `outputs/logs/<run_id>.jsonl`.

| Drift signal | Measure / threshold | Action |
|---|---|---|
| JD change | skill-set Jaccard distance > 0.20 or embedding cosine distance > 0.15 | Refresh JD vectors and flag affected plans for new DRAFT |
| Feature drift | PSI > 0.10 warn; PSI > 0.25 act | Warn L&D; recompute features and affected DRAFT plans |
| Promotion-bar change | Any target competency level changes | Version matrix; re-evaluate affected development plans for human review |
| Unknown-skill rate | > 0.10 of extracted skills absent from taxonomy | Queue taxonomy review; no automatic adoption |
| Schedule slippage | > 2 events/plan in 30 days or > 0.25 modules moved twice | Alert L&D/manager; review capacity assumptions |

All actions end in human review; triggers never approve or publish plans.

## 14. Synthetic data specification

Generator `scripts/generate_data.py`, seed `42`, deterministic canonical JSON/CSV and `data/raw/MANIFEST.sha256`. Forty employee rows live in `data/raw/profiles/employees.csv` with `employee_id,name,journey,shift_pattern,grade,team,manager_id,join_date,weekly_hours`; detailed evidence follows the §2 paths/contracts where compatible. Prompt 3-specific catalogue files are `data/raw/catalogues/modules.csv` with `module_id,title,skills,level,hours,prerequisites,tracks,version`, plus `rubric_templates.json`; schedule fixtures are CSV and event JSON under `data/raw/schedule/`. Resume and Week-1 notes are text files in their dedicated subfolders. JDs add weighted skills and a `competency_matrix`; interview feedback adds `positives`, `improvement_areas` with severity 1–3, `ratings`, and `verdict`. These stage-specific input contracts are adapted into the canonical Silver tables in §3. Approximately 40 employees include varied shift/leave patterns; at least 30 catalogue modules have a prerequisite DAG of depth ≥3. Outcomes dated after `2026-12-14` are isolated under `data/labels/`. Expected files include `data/labels/expected_gaps.json`, promotion/post-training CSV labels, `data/README.md`, and `data/raw/MANIFEST.sha256` (SHA-256 entries for raw and label files; the manifest does not hash itself). Labels are never referenced by non-label raw inputs.

| Case | Fixture |
|---|---|
| 1 `EMP-1001` | New hire with resume, interview positives/gaps, active JD, Week-1 item conflicting with formal JD, schedule. |
| 2 `EMP-2001` | Promotion candidate with current/target JD, competency matrix, appraisals, project evidence and 360 feedback. |
| 3 `EMP-3001` | Four-week PoC on a new streaming platform with current stack, target stack, brief, demo deadline and schedule. |
| 4 `EMP-9001`–`EMP-9005` | Individual defects: missing JD version; exposed synthetic Aadhaar/PAN/phone/email; contradictory fields; outdated JD plus missing schedule; mandatory fields absent/invalid enum. Include one combined multi-defect fixture. Each defect has expected rule ID. |

At least five distinct malformed conditions: absent JD version, PII in forbidden identity field, contradictory dates/levels, stale JD, absent schedule, missing required field, invalid enum. All malformed examples are synthetic.

## 15. Test plan mapped to rubric

| Rubric | Required proof |
|---|---|
| CONOPS | Business document has three journeys, personas, RACI, 10+ boundaries, numeric metrics. |
| Data pipeline / gates | Contract/schema tests; retries/idempotency; Bronze hash stable; Cases 1–3 pass; each Case 4 defect quarantined or masked with reason; no PII in downstream stores; quarantine cannot feed plans/metrics. |
| Feature store | Offline/online parity ≤`1e-9`; injected leakage rejected; point-in-time test; fairness paired-record test and shift/leave report. |
| Plans / schedule | Three plans prerequisite-valid; rubric weights sum to 1; 6h→1.5h event changes dates with diff; PoC deadline infeasible is AT_RISK with options; rollback byte-equal; duplicate event idempotent. |
| Versioning / demo | Full DAG repeat gives same plan hashes; fail-once stage retry leaves no partial output; manifest lineage resolves; drift triggers expected actions; Streamlit import smoke test and demo path. |

## 16. Build order and acceptance gates (Prompts 3–11)

| Prompt | Scope | Acceptance gate |
|---|---|---|
| 3 | Deterministic synthetic fixtures | Four cases and defects above; generator repeat has identical hashes; labels isolated. |
| 4 | Adapters, Bronze/Silver, DuckDB, vector, SQLite, parsing, audit | All stores initialize/populate; retries and idempotency demonstrated; no raw PII in logs. |
| 5 | Quality, privacy, RBAC, erasure | Cases 1–3 pass, Case 4 reason-coded; Silver masked; restricted role view proven. |
| 6 | Shared features, registry, fairness/leakage | Parity, leakage and fairness checks pass; feature metadata generated. |
| 7 | Plans and rubrics | Three plans in prerequisite order; every module has complete rubric; status DRAFT. |
| 8 | Schedule events and diff | 6h→1.5h diff, release and PoC scenarios; AT_RISK options; rollback and what-if. |
| 9 | DAG, lineage, monitoring | One-command pipeline, stage logs, failure/retry, reproducibility and drift triggers. |
| 10 | Streamlit review console | Full demo path; role filtering; approvals/audit; schedule simulator and monitoring. |
| 11 | Report, demo and package | Report evidence matches outputs; ≤5-minute script; checklist and ≤8MB zip or documented alternative. |

## 17. Decision log (ADR summary)

| ADR | Decision and trade-off |
|---|---|
| ADR-001 | Local files + manifest for Bronze: simple replay and hashes; not distributed storage. |
| ADR-002 | Parquet Silver + DuckDB OLAP: typed and fast local analytics; single-node scale only. |
| ADR-003 | ChromaDB with local MiniLM and TF-IDF fallback: demonstrates retrieval offline; semantic quality is not production-validated. |
| ADR-004 | SQLite OLTP/events: transactional, zero-service setup; unsuitable for concurrent production workloads. |
| ADR-005 | Deterministic taxonomy/rules before LLM: reproducible and private; less flexible language understanding. |
| ADR-006 | Shared custom feature registry/transforms: guarantees one formula path; lacks managed feature-store operations. |
| ADR-007 | In-repo DAG and polling listener: observable and easy to demo; no distributed scheduler/broker. |
| ADR-008 | Human approval and explicit DRAFT status: protects consequential decisions; adds review latency by design. |
| ADR-009 | Synthetic data only: safe and repeatable; cannot establish real-world validity or fairness. |

## 18. User-facing application surfaces

`make app` launches `app/streamlit_app.py`, the Prompt 10 review console. Its pages are Overview, Data intake, People and catalogue, Data and quality gates, Features, Plan and evaluation, Schedule simulator, Governance, and Monitoring. Data intake saves supported synthetic files or a validated category-layout ZIP to the shared local input tree, offers a full batch or employee-scoped pipeline run, and provides a typed-confirmation reset for local inputs, stores, labels, and outputs while preserving code/config. Batch plan generation selects all Silver profiles with supported onboarding, promotion, or PoC journeys. People and catalogue shows roster and Silver snapshots, masked raw-source previews, provenance hashes, derived skill gaps, selected modules, and the preloaded taxonomy/catalogue. The pages render existing pipeline, quality, feature, planning, scheduler, governance, versioning, and monitoring outputs; review decisions use `ldpipe.orchestration.reviews.record_decision` and the SQLite `approvals` table. The walkthrough sequence is maintained in `README.md` under `Demo path`.

`make portal` launches root-level `portal_app.py`, a separate employee and manager experience over the same repository data root, roster, Silver records, plan files, RBAC views, review service, scheduler, and event listener. Its root-level entry point keeps Streamlit from discovering the review console's adjacent `app/pages/` modules as portal navigation. Employee view lists all roster profiles; plan creation is available for onboarding, promotion, or PoC journeys whose records are not quarantined, while unsupported or quarantined profiles show the reason no plan is available. Manager view is scoped to direct reports in the roster, offers draft creation for supported direct reports without a plan, plan decisions through the shared approval service, and previews/versioned updates for capacity changes, leave/absence, delivery crunches, and travel. Approval requires manager acknowledgment of employee context/source records, evidence-based skill focus, and module matches/prerequisites/schedule/rubrics. The persona selector supports local demonstration; this prototype has no authentication or identity provider.

## Assumptions

- Feature levels use 0–5; normalized scores use 0–1. Missing feature denominator returns zero plus a quality flag.
- Configuration supplies weekly cap, retention values, thresholds and default schedule capacity; stated defaults are prototype values.
- Prompt 2 freezes interfaces; implementation may choose internal class names so long as file/table/field contracts remain compatible.
- Vector search is advisory; deterministic rules remain available if embeddings cannot be loaded offline.

## Open questions

1. Should feature cutoff use the business brief’s synthetic evaluation date (`2026-12-14`) for all cases, or should each case have its own `as_of` date?
2. Does course material prescribe a specific DPDP citation or retention interpretation?
