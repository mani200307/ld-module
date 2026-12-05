# AI Systems Assignment I – Prompt Pack & Architecture Blueprint

Dec 5, 2026 · @Mani

## How to use this pack

Run Prompts 0 to 11 in order inside one repo with the same AI coding assistant, and stop at each review gate before moving on. Every prompt reads the files the earlier ones produced, so skipping one breaks the next.

1. Create an empty repo `ldpipe/` and save the Prompt 0 text as `AGENTS.md` in its root. Claude Code reads `CLAUDE.md`, GitHub Copilot reads `.github/copilot-instructions.md`, Cursor reads `AGENTS.md`: copy the same file under your tool's name.
2. Run Prompts 1 to 3 together as a team (business doc, tech spec, dataset) so all five of you freeze the same scope and schemas. Then split the build.
3. After each prompt, run its review gate, paste any failing output straight back to the AI to fix, and commit with a tag `p<N>-done`. Those tags double as your versioning evidence for Task 6.

| Prompt | Produces | Assignment task | Rubric weight | Review gate (what you check) |
| --- | --- | --- | --- | --- |
| 0 | `AGENTS.md` | All | n/a | You agree with the stack and the must-not-do list |
| 1 | `docs/01_BUSINESS.md` | Task 1 | 15% | Three journeys, four personas, metrics with numbers |
| 2 | `docs/02_TECH_SPEC.md` | Tasks 2 to 6 design | 85% | Every task has a section; table schemas are defined |
| 3 | `data/` synthetic dataset | Submission rules | n/a | Four cases exist; Case 4 has at least three defects |
| 4 | Ingestion and storage layers | Task 2 | 30% | Bronze, Silver, DuckDB, vector, SQLite all populated; audit log written |
| 5 | Quality and privacy gates | Task 3 | 30% | Cases 1 to 3 pass; Case 4 quarantined with reason codes; PII masked |
| 6 | Feature store | Task 4 | 20% | Skew test and leakage test pass; fairness check runs |
| 7 | Plan and rubric engine | Task 5 | 20% | Three plans in prerequisite order; each module has a rubric |
| 8 | Schedule engine | Task 5 | 20% | 6 h to 1.5 h per week event produces a versioned diff |
| 9 | Orchestration, versioning, monitoring | Task 6 | 15% | One command runs all stages; logs show a failure handled |
| 10 | Streamlit app | Demo | 15% | You can click through the full demo path |
| 11 | Report and demo script | Submission | All | Report covers every deliverable line of the assignment |

Suggested split after Prompt 3:

- Person A: Prompt 4 (ingestion and storage)
- Person B: Prompt 5 (quality gates and privacy)
- Person C: Prompt 6 (features and fairness)
- Person D: Prompts 7 and 8 (plan and schedule engines)
- Person E: Prompts 9, 10 and 11 (orchestration, Streamlit, report)

C and D depend on the schemas from A and B, so freeze the Prompt 2 table definitions before anyone starts.

## Architecture blueprint

The pipeline is one governed path: ingest raw data, gate it, store it in purpose-built layers, compute features once, then generate plans and re-plan on events.

&#91;embedded content: architecture blueprint · 8 layers, 1 gate\]

Read it top-down. Every source lands raw in Bronze; the gate either passes a record into Silver, the vector store and the warehouse, or quarantines it with a reason code. The engines read only gated data and write only to the OLTP store, and humans approve in Streamlit.

### Run modes

| Mode | Trigger | What runs | Example |
| --- | --- | --- | --- |
| Batch | Nightly or pre-joining schedule | Ingest all feeds, gates, feature refresh, promotion sweep | Pre-joining prep for next month's joiners |
| On-demand | Button or API call | Single-employee ingest, features, plan and rubric | Plan after the Week-1 check-in; PoC tagging |
| Event-driven | A new row in the `events` table | Schedule engine only: recompute timeline, store diff | Release crunch cuts study time from 6 h to 1.5 h a week |

### Repository layout

```text
ldpipe/
  AGENTS.md
  docs/            01_BUSINESS.md, 02_TECH_SPEC.md, 03_REPORT.md, adr/
  data/
    raw/           inputs: profiles/, catalogues/, schedule/, adhoc/
    bronze/        immutable copies + manifest.json
    silver/        parquet
    quarantine/    rejected records + reason codes
  src/ldpipe/
    config.py  logging_utils.py
    ingestion/     adapters.py  retry.py  audit.py
    quality/       rules.py  pii.py  gate.py  rbac.py
    storage/       bronze.py  silver.py  olap.py  vector.py  oltp.py
    features/      transforms.py  registry.yaml  store.py  leakage.py  fairness.py
    engine/        planner.py  rubrics.py  scheduler.py  events.py  diff.py
    orchestration/ pipeline.py  versioning.py  monitoring.py
  app/             streamlit_app.py  pages/
  tests/
  scripts/         generate_data.py  run_pipeline.py  run_demo.py
  Makefile  requirements.txt
```

## Tech stack and justification

Everything runs locally on Python 3.11 with free libraries and no API key, so the demo is reproducible on any teammate's laptop. The rubric asks you to justify tool choices, so the last column is your "production equivalent" line for the report.

| Concern | Choice | Why this one | Production equivalent |
| --- | --- | --- | --- |
| Bronze (raw) | Files plus `manifest.json` with SHA-256 per file | Immutable, replayable, zero setup | S3 or ADLS with object versioning |
| Silver (cleansed) | Parquet via pandas and pyarrow | Typed, columnar, schema-versioned | Delta or Iceberg tables |
| OLAP | DuckDB | In-process SQL, fast point-in-time joins | Snowflake, BigQuery, Redshift |
| Vector store | ChromaDB (persistent) | Local, metadata filters for provenance | pgvector, OpenSearch, Pinecone |
| Embeddings | `all-MiniLM-L6-v2`, fallback TF-IDF behind one interface | Works offline if the model download fails | Managed embedding API |
| OLTP | SQLite | Transactions, low-latency reads for the app and events | PostgreSQL |
| Validation | Pydantic v2 plus a rules module | Typed schemas, clear error paths | Great Expectations, Soda |
| PII | Regex detectors for India (Aadhaar, PAN, phone, email); Presidio optional | Deterministic, auditable, no model download | Presidio plus DLP service |
| Feature store | Custom registry (`registry.yaml`) plus shared transforms; offline in DuckDB, online in SQLite | One code path guarantees no skew; Feast needs infra that adds demo risk | Feast, Tecton, Databricks Feature Store |
| Extraction and generation | Rule and taxonomy based by default; optional LLM behind a `LLMClient` interface with a mock | Reproducible output, no PII leaves the machine | Hosted LLM with a PII proxy |
| Events | SQLite `events` table plus a polling listener | Shows event-driven design without a broker | Kafka, EventBridge, SQS |
| Orchestration | In-repo DAG runner with retry, timing and JSONL logs per stage | Fully visible in the demo; no server to run | Airflow, Prefect, Dagster |
| Versioning | Git tags, dataset manifests, `versions.yaml` for rules and prompts, `plan_versions` table | Reproduce any past plan from the versions it recorded | DVC, MLflow, lakeFS |
| Monitoring | PSI and KS drift checks in `monitoring.py`, results to DuckDB | Simple, explainable triggers | Evidently, Grafana |
| UI | Streamlit | Required by your team plan; fast to build | Internal web app |
| Tests | pytest | Skew, leakage and gate tests are your proof | CI pipeline |

### Storage layer contract

| Layer | Written by | Holds | Never contains |
| --- | --- | --- | --- |
| Bronze | Ingestion | Raw files as received, source id, ingest time, hash | Edits or masking |
| Silver | Quality gate (pass path) | Typed, validated, PII-masked records with provenance | Failed records |
| Quarantine | Quality gate (fail path) | Rejected records, reason codes, rule version | Anything used by features |
| OLAP | Silver loader, feature jobs, monitors | Dimensional tables, feature history, drift and fairness stats | Raw PII |
| Vector | Silver loader | JD, rubric and PoC guide chunks with source, version, date | Interview notes or appraisals |
| OLTP | Plan and schedule engines | Active plans, timelines, approvals, events, online features | History older than the current and previous version |

## Prompt 0: the agent file (`AGENTS.md`)

Save the block below, unchanged, as `AGENTS.md` in the repo root before anything else. It is the standing brief your AI reads at the start of every session, so later prompts can stay short.

```markdown
# AGENTS.md - ldpipe

## Project
ldpipe is a university assignment prototype: "End-to-End Data & Feature Pipeline for an AI-Enabled L&D Competency, Onboarding & Career Progression System" (Architecting AI Systems, Assignment I). It ingests employee, catalogue, schedule and ad-hoc data, gates it for quality and privacy, builds features once for offline and online use, generates prerequisite-ordered training plans with evaluation rubrics, and re-plans when a work-schedule event arrives. Humans approve every consequential outcome.

## Three employee journeys (all share one pipeline)
1. New-hire onboarding: resume, interview feedback, JD, Week-1 "unsaid" expectations.
2. Internal promotion: current vs target JD and competency matrix, appraisals, 360 feedback.
3. Work-stack / assignment / PoC shift: current stack, PoC brief, target platform, tight delivery window.

## Hard rules (never break)
- AI recommends and drafts; a human approves. Never auto-approve a promotion, fail a probation, or finalise a plan. Every plan has status DRAFT until a reviewer approves it in the app.
- No real personal data anywhere. All data is synthetic and generated by scripts/generate_data.py with seed 42.
- No network calls at runtime. No API keys. If an LLM is used it sits behind LLMClient with a deterministic mock as default.
- PII (Aadhaar, PAN, phone, email, address) is masked before data enters Silver. Raw PII exists only in Bronze and is never logged.
- No data leakage: features are computed point-in-time (as_of). Outcome fields (promotion_outcome, post_training_score, final_rating_after_as_of) are never used as features.
- No training-serving skew: offline and online features come from the same functions in src/ldpipe/features/transforms.py. Never re-implement a formula elsewhere.
- Fairness: shift work and approved leave change the schedule, never the score, relevance or readiness of a person. A test must prove this.
- Never change a schema, table name or file path defined in docs/02_TECH_SPEC.md without updating that document in the same change.
- Never invent fields, sources or metrics that are not in docs/. If something is missing, ask.

## Stack
Python 3.11, pandas, pyarrow, pydantic v2, DuckDB (OLAP), SQLite (OLTP), ChromaDB (vector) with sentence-transformers all-MiniLM-L6-v2 and a TF-IDF fallback, PyYAML, Streamlit, pytest. Keep dependencies minimal and pinned in requirements.txt.

## Conventions
- Type hints everywhere; small pure functions; docstrings state inputs, outputs, and failure behaviour.
- All config in config/*.yaml (paths, thresholds, rule versions). No magic numbers in code.
- Structured logging: one JSON object per line with ts, stage, run_id, record_id, event, status, duration_ms, details. Never log raw PII.
- Every pipeline stage is idempotent: running it twice gives the same result.
- Every generated artefact (plan, rubric, feature row, timeline) records the versions it was built from: dataset hash, feature registry version, rules version, prompt or scoring version.
- Time handling: ISO 8601 dates, a single clock function now() that tests can freeze.

## How to work
1. Before coding, restate the task in two sentences and list the files you will create or change.
2. Work in small steps. After each step run the tests and show the result.
3. Write tests with the code, not after. Prefer tests that prove the rules above.
4. When finished, print: what you built, how to run it, how to test it, what is left, and any assumption you made.
5. Do not start work that belongs to a later prompt. Stop and wait for review.

## Commands (keep these working)
- make setup        install dependencies
- make data         generate synthetic data
- make pipeline     run end-to-end (ingest, gates, features, plans)
- make event        fire a sample schedule-change event
- make test         run pytest
- make app          launch Streamlit

## Definition of done for any stage
Code runs from a clean clone with the commands above, tests pass, logs are written, the stage is documented in docs/02_TECH_SPEC.md, and the output for Cases 1 to 4 can be shown in the app.
```

Review gate: read the "Hard rules" list once and confirm it matches what your professor wants to see. Change it now, not later.

## Prompt 1: business document

This prompt produces the "what this assignment means" document and covers Task 1 (15% of the grade). Save the assignment text as `docs/00_ASSIGNMENT.md` first so the AI can read it.

```text
Read AGENTS.md and docs/00_ASSIGNMENT.md completely. Do not write any code in this step.

Write docs/01_BUSINESS.md, the business document for this assignment. Audience: a professor grading Task 1 (Problem Formulation and CONOPS) and a new teammate who has not read the assignment. Use plain English, prefer tables to paragraphs, keep it under 3,000 words.

Use a fictional company, Northwind Technologies (about 2,000 employees, India-based, so India's DPDP Act 2023 applies).

Sections, in this order:
1. What this assignment means in plain language (max 150 words): the problem, who it is for, what done looks like.
2. Business problem and value: static catalogues versus real job demands, cost of the status quo, what the Enterprise L&D and Talent Platform Team wants.
3. Scope: in scope, out of scope, assumptions.
4. The three employee journeys (New-Hire Onboarding, Internal Promotion, Work-Stack / Assignment / PoC Shift). For each: trigger, inputs, as-is pain, to-be flow in 6 to 8 steps, outputs, who approves, run mode (batch, on-demand or event-driven).
5. Personas: employee, reporting or hiring or PoC manager, L&D partner, SME assessor. For each: goals, pains, what they see, what they approve, and data they must NOT see.
6. Human-AI interaction posture: AI recommends and drafts, humans review and approve. Include a RACI table for these decisions: plan approval, rubric sign-off, promotion nomination, probation outcome, accepting a schedule change.
7. Operational constraints and at least 10 explicit must-not-do boundaries (for example: never auto-approve a promotion, never fail a probation, never show interview notes to peers, never penalise shift work or leave).
8. Data source map: one table with source name, structured or unstructured, owning system, example, update frequency, sensitivity (Low, Medium, High), journeys that use it. Cover every source named in the assignment.
9. Run modes: batch, on-demand, event-driven, each with trigger, example and expected latency.
10. Success metrics in three tables (Business, ML/AI, Non-functional). Each row: metric, definition or formula, prototype target, how it is measured on the synthetic data, owner. Must include: plan relevance, rubric clarity, schedule-update latency, skill lift after training, fairness parity across shift and leave, auditability, quality-gate catch rate, PII leakage. Mark targets as prototype targets on synthetic data and justify each in one line.
11. Top 8 risks with mitigations.
12. Success criteria mapped to the five rubric components of the assignment.
13. Glossary.

Include two Mermaid diagrams: a stakeholder flow diagram and a one-page journey overview.

End with: (a) assumptions you made, (b) at most 5 open questions for me. Do not stop to ask questions before writing; state assumptions and proceed.
```

Review gate:

- Each of the three journeys has a different trigger and a different run mode.
- The must-not-do list includes human approval for promotions and probation.
- Every metric has a number and a way to measure it on synthetic data.
- Fairness metric names the groups compared (shift pattern, leave status).

## Prompt 2: technical specification

This is the most important prompt: every later prompt implements what this document says, and it carries the weight of the 30% data-pipeline and 20% feature-store rubric rows. Read the output slowly.

```text
Read AGENTS.md, docs/00_ASSIGNMENT.md and docs/01_BUSINESS.md. Do not write code in this step.

Write docs/02_TECH_SPEC.md, the technical specification that every later step will implement. Be precise: exact names, types, formulas, file paths and thresholds. Use tables and Mermaid diagrams. Do not change this architecture:

Sources (profiles, catalogues, schedule signals, ad-hoc documents) -> Ingestion adapters -> Bronze (raw files + manifest) -> Quality and privacy gate (pass -> Silver, fail -> Quarantine) -> Silver (parquet), OLAP (DuckDB), Vector store (ChromaDB) -> Feature store (offline DuckDB, online SQLite, one transform code path) -> Plan and rubric engine, Schedule engine (event listener) -> OLTP (SQLite) -> Streamlit review console. Orchestration, versioning and monitoring cover every layer.

Required sections:
1. System overview, a Mermaid architecture diagram, and a Mermaid sequence diagram for each run mode (batch, on-demand, event-driven).
2. Data contracts: for every raw input (resume, JD with competency matrix, interview feedback, Week-1 unsaid notes, appraisal, 360 feedback, PoC brief, module catalogue, rubric template, HRMS leave and shift feed, calendar and sprint, release and PoC events, ad-hoc transcripts, KT docs and meeting notes) give file format, path, required fields, optional fields, types, and one example.
3. Storage design: Bronze layout and manifest.json format; Silver parquet tables; DuckDB DDL (dimensions, facts, feature history, metrics); Chroma collections and metadata fields; SQLite DDL for employees, plans, plan_modules, evaluations, plan_versions, timeline_diffs, events, approvals, audit_log, quarantine, online_features.
4. Ingestion: one flow per data category, adapter interface, retry policy (max 3 attempts, exponential backoff, which errors are retryable), idempotency key, structured audit-log schema.
5. Unstructured parsing: how Week-1 unsaid notes, PoC briefs and ad-hoc documents are split, how responsibilities, tools and skills are extracted using a skills taxonomy (config/skills_taxonomy.yaml), how each item is reconciled against the formal JD or current assignment (covered, new_unsaid, conflicting), and how it is stored with provenance (source_id, doc_version, span, extractor_version, confidence).
6. Quality gates: a rule catalogue table with rule_id, check, severity (block or warn), action (quarantine, fallback or mask), and fallback route. Must cover: schema validation, missing mandatory fields, outdated JD or rubric version, sharp feedback conflicts, missing schedule feed, PII detection and masking, and contradictory fields.
7. Privacy and governance: PII patterns for India (Aadhaar, PAN, phone, email, address), masking method, an RBAC matrix (roles by data class: interview notes, promotion committee inputs, calendar details, appraisals, plans), a DPDP Act 2023 mapping table (principle, control, where implemented) covering purpose limitation, data minimisation, accuracy, storage limitation, security safeguards, breach logging, access and erasure. Mention that the Act has an employment-related legitimate use and flag that for verification with course material or counsel.
8. Feature catalogue: table with name, journey, source, formula, type, as_of rule, skew safeguard, leakage safeguard, fairness note. Include at least these features: jd_skill_coverage, jd_semantic_similarity, interview_strength, improvement_severity, unsaid_responsibility_delta, promotion_readiness_gap, stack_delta, ramp_urgency, weekly_available_hours, high_load_weeks, load_factor, prerequisite_depth, capacity_ratio. Define each formula exactly. Define the registry.yaml format and the offline and online retrieval API.
9. Skew, leakage and fairness design with the concrete tests that will prove each one.
10. Plan engine algorithm with pseudocode: gaps -> candidate modules (retrieval plus rules) -> priority score -> add missing prerequisites -> topological order -> capacity-constrained scheduling -> attach evaluation. Say how the three journeys differ.
11. Evaluation rubric model: fields per module (hands-on task or demo, criteria with weights, pass threshold, reviewer role, evidence required).
12. Schedule engine: event types, event schema, recalculation algorithm and its invariants (never break prerequisites, never schedule inside a blocked window, keep each checkpoint after its module), behaviour when a deadline becomes infeasible (flag and propose options, a human decides), timeline-diff schema, versioning and rollback.
13. Versioning, orchestration and observability: what is versioned and how, DAG stages, stage-log schema, failure handling, drift signals (JD change, feature PSI, promotion-bar change, unknown-skill rate, schedule slippage rate) with thresholds and the action each triggers.
14. Synthetic data specification: files, counts, the four cases in detail, and a list of at least 5 distinct defects for the malformed Case 4 records.
15. Test plan mapped to the five rubric components.
16. Build order with acceptance criteria for each later prompt (3 to 11).
17. Decision log (ADR style) with trade-offs, for use in the report.

End with assumptions and at most 5 open questions. Do not stop to ask questions before writing.
```

Review gate:

- Every table in section 3 has columns and types, not just names.
- Each of the 13 features has a formula you can compute by hand.
- The rule catalogue has at least 10 rules with a fallback route each.
- The schedule engine states its invariants as testable sentences.
- Freeze this file: later prompts treat it as the contract.

## Prompt 3: synthetic dataset

There is no real dataset, so this prompt builds one deterministically from a script. It includes a background cohort of about 40 employees, which you need to test fairness across shifts and leave, plus separate outcome labels, which you need to prove there is no leakage.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (section 14 and the data contracts in section 2).

Implement scripts/generate_data.py, a deterministic generator (random seed 42, no network, no Faker needed) that writes a realistic synthetic dataset for the fictional company Northwind Technologies into data/raw/. Use Indian-style fictional names. The pipeline reference date is as_of = 2026-12-14. Follow the data contracts exactly. Also write data/README.md (data dictionary) and tests/test_data.py.

Files to generate:
- profiles/employees.csv: about 40 rows. Columns per spec, including shift_pattern (day, rotational, night), grade, team, manager_id, join_date. The three case employees plus a background cohort with varied shift and leave patterns, so fairness can be measured.
- profiles/resumes/<employee_id>.txt, profiles/interview_feedback/<employee_id>.json (positives, improvement areas with severity 1 to 3, per-competency ratings, verdict), profiles/week1_notes/<employee_id>.txt (informal prose with unsaid expectations: undocumented handoffs, legacy tool quirks, stakeholder habits).
- profiles/jds/<jd_id>_v<N>.json: JD with version, effective_date, required skills with importance weights, responsibilities, and a competency matrix (levels 1 to 5). Include v1, v2 and v3 for the new-hire JD, with v3 current.
- profiles/appraisals/<employee_id>_<year>.json and profiles/feedback_360/<employee_id>.json (at least 5 reviewers with a mild conflict between two of them).
- profiles/poc_briefs/<project_id>.md.
- catalogues/modules.csv: at least 30 modules across backend, cloud, data, streaming, testing, leadership and communication; columns module_id, title, skills, level, hours, prerequisites (a real DAG with depth up to 3), tracks, version. catalogues/rubric_templates.json: per module family, a hands-on task, criteria with weights summing to 1, pass threshold, reviewer role.
- schedule/leave_shift_feed.csv, schedule/calendar_events.csv (releases, audits, quarter-end, travel, PoC demos), schedule/events/*.json (sample schedule-change events, including a two-week release crunch, a PoC deadline moved earlier, and approved leave that cuts study time from 6 to 1.5 hours a week).
- adhoc/transcripts/*.txt, adhoc/kt_docs/*.md, adhoc/meeting_notes/*.md linked to the case employees.
- labels/promotion_outcomes.csv and labels/post_training_scores.csv: outcomes dated AFTER as_of, kept in a separate folder, used only to prove the leakage guard.
- labels/expected_gaps.json: the true skill gaps of Cases 1 to 3, used to score plan relevance.

Cases:
- Case 1, EMP-1001, new hire: Java backend developer, JD v3, interview positives and gaps, Week-1 notes with at least 4 unsaid responsibilities (one conflicts with the JD).
- Case 2, EMP-2001, internal promotion: Senior Engineer to Tech Lead, three yearly appraisals, 360 feedback, target JD with competency matrix.
- Case 3, EMP-3001, PoC: Java and Spring developer with a 4-week PoC on a new event-streaming platform, tight delivery window, PoC brief with target tools.
- Case 4, malformed records, one file set per defect so each gate rule can be shown separately: EMP-9001 missing JD version; EMP-9002 resume and notes with exposed Aadhaar, PAN, phone and email; EMP-9003 contradictory fields (verdict Reject but all ratings 5, join_date after as_of); EMP-9004 outdated JD v1 referenced and no schedule feed rows; EMP-9005 missing mandatory fields and an invalid enum value. Also include one record combining several defects.
- Case employees get a baseline learning budget of 6 hours a week; the background cohort varies.

Acceptance: running make data twice produces byte-identical files (verify with a hash manifest written to data/raw/MANIFEST.sha256). tests/test_data.py checks counts, referential integrity, that the module prerequisite graph is acyclic, that Case 4 files contain the intended defects, and that no label file is referenced by any other folder.
```

Review gate:

- Open each Case 4 record and confirm the defect is really there.
- `make data` twice gives identical hashes.
- The module prerequisite graph has chains of depth 3, so the schedule engine has something to protect.
- Read the Week-1 notes: they should sound like a human wrote them, with at least one statement that disagrees with the JD.

## Prompt 4: ingestion and storage layers

Task 2, the first half of the 30% data-pipeline weight. This prompt builds ingestion, raw storage, the parsers for unstructured text, and the empty-but-ready Silver, OLAP, vector and OLTP stores. The quality gate comes next, so here records move to a staging area, not yet to Silver.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (sections 3, 4 and 5). Implement exactly what the spec says. Do not touch quality gates yet.

Build:
1. src/ldpipe/config.py and config/*.yaml (paths, retry settings, thresholds), and src/ldpipe/logging_utils.py (JSON-lines logger with ts, stage, run_id, record_id, event, status, duration_ms, details; raw PII must never be logged).
2. src/ldpipe/ingestion/: one adapter per category (profiles, catalogues, schedule signals, ad-hoc documents) behind a common interface; retry.py (max 3 attempts, exponential backoff, only retryable errors, a --inject-failure flag that simulates a transient failure for the demo); audit.py (writes every ingest attempt to the SQLite audit_log table and to logs/audit.jsonl with source, hash, attempt, outcome, error class).
3. src/ldpipe/storage/bronze.py: copies raw files unchanged into data/bronze/<source>/<date>/, writes manifest.json with SHA-256, size, source id and ingest time; ingesting the same file twice is a no-op (idempotent).
4. Parsers: structured parsers for CSV and JSON; unstructured parsers for Week-1 notes, PoC briefs, transcripts, KT docs and meeting notes that split text into sections, extract responsibilities, tools and skills using config/skills_taxonomy.yaml, and reconcile each item against the JD or current assignment as covered, new_unsaid or conflicting. Each extracted item carries provenance: source_id, doc_version, span (character offsets), extractor_version, confidence. Put the taxonomy and the extractor behind an interface so an LLM extractor could be plugged in later; the default is the deterministic rule-based one.
5. Storage initialisers: src/ldpipe/storage/silver.py (parquet writer with schema version), olap.py (DuckDB DDL from the spec), vector.py (Chroma collections for JDs, rubrics and PoC guides with metadata source, version, effective_date; use sentence-transformers all-MiniLM-L6-v2 if available, otherwise TF-IDF behind the same Embedder interface), oltp.py (SQLite DDL from the spec). Each has an init function and a small write/read API, and tests.
6. A CLI: python -m ldpipe.ingestion --mode batch|on-demand --employee EMP-1001 [--inject-failure].
7. Tests: idempotent ingest, retry then success, retry exhausted then audit entry, parser output for Cases 1 to 3 (unsaid items reconciled correctly, including the one that conflicts with the JD), embedder fallback works when sentence-transformers is missing.

When done, run the ingest for all cases and print: row counts per layer, an example parsed Week-1 note with its provenance, and the last 10 lines of the audit log. Then stop.
```

Review gate:

- `data/bronze/manifest.json` exists and re-running ingest changes nothing.
- With `--inject-failure` you see attempt 1 fail, attempt 2 succeed, in the audit log.
- The parsed Week-1 note for EMP-1001 shows items tagged `covered`, `new_unsaid` and `conflicting`, each with a span and confidence.
- DuckDB, SQLite and Chroma files all exist and their schemas match the spec.

## Prompt 5: quality gates, privacy and governance

Task 3, the other half of the 30% weight. The demo moment here is a valid record flowing to Silver while a malformed one lands in quarantine with a readable reason.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (sections 6 and 7). Implement the gate between parsing and Silver.

Build:
1. src/ldpipe/quality/rules.py: every rule in the spec's rule catalogue as a small pure function returning rule_id, status, severity, message, field. Cover: schema validation (pydantic), missing mandatory fields, outdated JD or rubric version (compare against the latest effective version), sharp feedback conflicts (for example verdict contradicts ratings or notes), missing schedule feed, contradictory fields (dates, enums), and PII detection.
2. src/ldpipe/quality/pii.py: detectors for Aadhaar (12 digits, with or without spaces), PAN (5 letters, 4 digits, 1 letter), Indian phone numbers, email addresses and street-address patterns; a mask() that replaces matches with typed tokens such as [AADHAAR_MASKED], keeps a salted hash for joins, and returns a report of what was found (types and counts, never values).
3. src/ldpipe/quality/gate.py: runs all rules per record and routes it. Pass -> Silver (masked, with provenance and the gate version). Warn -> Silver with a flag. Block -> quarantine table and data/quarantine/ with the original record reference, all failed rule_ids, and a reason in plain English. Implement the fallback routes from the spec: outdated JD -> use latest JD and flag; missing schedule feed -> use the default capacity policy and flag capacity_source=default; PII found -> mask and pass with a warning unless it sits in a field that must never contain it, then block.
4. Make sure a quarantined record can never reach features, plans or metrics: write a test that tries to load quarantined IDs downstream and fails.
5. src/ldpipe/quality/rbac.py: role-based views (employee, manager, l_and_d_partner, sme_assessor, promotion_committee, admin) over each data class per the spec's RBAC matrix; a function get_view(role, dataset, employee_id) that drops or masks fields; every access is written to the audit log.
6. DPDP controls in code: purpose tags on every Silver table, retention_until dates, an erase_employee(employee_id) function that removes the employee from Silver, OLAP, vector, OLTP and writes an erasure audit entry, and a data-access report.
7. A gate report: python -m ldpipe.quality --report writes outputs/gate_report.md and .json with a table of every record, outcome, rule_ids, fallback used, and PII types found.
8. Tests: Cases 1 to 3 pass; each Case 4 record is caught by exactly the intended rule; masking leaves no PII in Silver (scan every Silver file); RBAC denies an SME assessor from reading interview notes and a manager from reading promotion committee inputs; erase works.

When done, run the gate on everything and print the gate report. Then stop.
```

Review gate:

- Open `outputs/gate_report.md`: Cases 1 to 3 pass, EMP-9001 to 9005 are quarantined or flagged with the intended reasons.
- Search Silver files for the Aadhaar and PAN values from EMP-9002: zero hits.
- Ask the AI to show the RBAC test output.
- Read two quarantine reasons aloud: would a non-technical HR partner understand them?

## Prompt 6: feature engineering and feature store

Task 4, 20% of the grade. The idea graders look for is one code path for every feature, so offline and online values cannot disagree, plus tests that prove it.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (sections 8 and 9). Implement the feature layer from Silver data only, never from Bronze or quarantine.

Build:
1. src/ldpipe/features/transforms.py: pure functions, one per feature in the catalogue (jd_skill_coverage, jd_semantic_similarity, interview_strength, improvement_severity, unsaid_responsibility_delta, promotion_readiness_gap, stack_delta, ramp_urgency, weekly_available_hours, high_load_weeks, load_factor, prerequisite_depth, capacity_ratio). Each takes plain inputs plus an as_of date and returns a value. This is the ONLY place where a formula lives.
2. src/ldpipe/features/registry.yaml: for each feature the name, version, journey, source tables, formula text, owner, as_of rule, dtype, null policy, tags (fitment, capacity), and a fairness tag (affects_scoring: true or false). Registry changes bump a registry version.
3. src/ldpipe/features/store.py: offline retrieval get_offline_features(employee_ids, as_of) with point-in-time correctness in DuckDB (only source rows with event_ts <= as_of); online retrieval get_online_features(employee_id) from the SQLite online_features table; materialise(as_of) computes with transforms.py and writes both stores with feature version, registry version and dataset hash.
4. src/ldpipe/features/leakage.py: a guard that (a) fails if any registry feature reads from the labels folder or from a column tagged outcome, (b) fails if any source row used has event_ts > as_of, and (c) provides a time-based backtest splitter that never trains on rows after the cut-off.
5. src/ldpipe/features/fairness.py: computes plan-relevance inputs and readiness features for the background cohort grouped by shift_pattern and leave status, and reports a parity ratio and absolute gap per group. Capacity features (weekly_available_hours, high_load_weeks, load_factor, capacity_ratio) must only feed scheduling and never any fitment, readiness or relevance feature; enforce this through the fairness tag and a test.
6. A generator for docs/feature_metadata.md from the registry: names, sources, formulas, skew and leakage safeguards, fairness notes.
7. Tests: (a) skew: for every feature and every case, offline value equals online value within 1e-9; (b) leakage: inject a fake feature reading labels/post_training_scores.csv and show the guard fails; inject a row dated after as_of and show it is excluded; (c) fairness: changing an employee's shift pattern or leave days changes no fitment or readiness feature and the parity ratio is at least 0.95; (d) determinism: materialising twice gives the same hash; (e) quarantined employees get no features.

When done, print the feature table for Cases 1 to 3, the skew test result, the leakage test result, and the fairness parity report. Then stop.
```

Review gate:

- Compute one feature by hand for one case and compare with the store.
- The leakage test fails on purpose when you inject a forbidden column. Ask the AI to show that failure, then the fix.
- `docs/feature_metadata.md` lists skew, leakage and fairness safeguards per feature: this goes straight into the report.
- Capacity features are tagged `affects_scoring: false`.

## Prompt 7: plan and evaluation-rubric engine

Task 5, first half of the 20% engine weight. Three journeys, one engine, three visibly different plans.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (sections 10 and 11). Use only gated Silver data and the feature store.

Build src/ldpipe/engine/planner.py and rubrics.py:
1. Gap detection per journey from features: onboarding uses JD gaps, interview improvement areas and unsaid-responsibility delta; promotion uses the competency matrix gap between current evidence and target level; PoC shift uses stack_delta and ramp_urgency.
2. Candidate modules: retrieve from the vector store by skill and gap text, filter by track and level, then rank with a transparent priority score = gap_weight x relevance x urgency (formula from the spec).
3. Prerequisite closure: if a chosen module has missing prerequisites, add them and flag them as added_prerequisite. Topologically order the modules and break ties by priority. Detect and report any cycle.
4. Journey differences: onboarding is broad and ordered for the first 90 days; promotion is leadership and scope heavy with stretch assignments; PoC is time-boxed to the delivery window, keeps only critical-path modules in the plan and puts the rest in a deferred list, with just-in-time ordering.
5. Initial scheduling: place modules into weeks using weekly_available_hours and blocked windows, never exceeding capacity, never before a prerequisite finishes. Output a dated timeline.
6. Evaluation criteria per module (rubrics.py): hands-on task or demo deliverable, criteria with weights, pass threshold, designated reviewer role and the reviewer assigned (SME or manager), evidence required, and an evaluation checkpoint date after the module ends. Fill from rubric_templates.json and adapt to the employee's context.
7. Explainability: every module has a why field naming the feature values and gap that triggered it.
8. Output: plan status is always DRAFT until a human approves; save to the OLTP plans, plan_modules and evaluations tables with version 1 and the dataset, registry, rules and scoring versions used; export outputs/plans/<employee_id>_v1.json and a readable .md.
9. Metrics: plan relevance (recall of labels/expected_gaps.json and precision of modules against it), rubric completeness (share of modules with all rubric fields), prerequisite violations (must be 0).
10. Tests: no prerequisite violations in any plan; every module has a rubric with weights summing to 1; plans for Cases 1, 2 and 3 are measurably different; same inputs give identical plans; a quarantined employee gets no plan.

When done, print for each of the three cases: the ordered module list with dates, the first module's rubric, and the three metrics. Then stop.
```

Review gate:

- Read the three plans side by side. The PoC plan must be short and urgent; the promotion plan must feel different from onboarding.
- Pick any module and trace its `why` back to a feature value.
- Prerequisite violations are exactly 0 and rubric completeness is 100%.
- Plan status says DRAFT, with no auto-approval anywhere.

## Prompt 8: event-driven schedule engine

Task 5, second half of the 20% engine weight, and the most visible part of your live demo: a schedule change goes in, a recalculated timeline and a diff come out.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (section 12). Build on the plans from the previous step.

Build src/ldpipe/engine/events.py, scheduler.py and diff.py:
1. Event model and queue: an events table in SQLite (event_id, type, employee_id or scope, payload, effective_from, effective_to, created_at, status). Event types: LEAVE_APPROVED, RELEASE_CRUNCH, PROJECT_DEADLINE_SHIFT, POC_DEMO_MOVED, SHIFT_CHANGE, TRAVEL, CAPACITY_OVERRIDE (for example 6 hours a week down to 1.5). Events are validated by the same quality gate rules where relevant. Duplicate event_id is ignored (idempotent).
2. Listener: a polling listener (python -m ldpipe.engine.listener --once | --watch) that picks pending events, finds affected active plans, recalculates, and marks the event processed or failed with a reason.
3. Recalculation in scheduler.py: recompute weekly capacity for the affected window from the registry's capacity features, then reschedule only the modules that are not yet complete. Invariants, each covered by a test: prerequisites are never broken; no module is scheduled inside a blocked window or above weekly capacity; every evaluation checkpoint stays after its module ends; completed modules never move; the order of unaffected modules stays stable (minimal change).
4. Infeasible deadline: if the new capacity cannot fit the critical-path modules before a hard deadline such as a PoC date, do not silently drop anything. Mark the plan AT_RISK, compute options (extend deadline by N days, defer named non-critical modules, add reviewer hours), store them as proposals, and require a human to choose.
5. Versioned timeline diff in diff.py: each recalculation creates plan version N+1 and a timeline_diffs row listing modules moved (old and new start and end), checkpoints moved, modules deferred, reason event_id, capacity before and after, and the versions used. Provide rollback(plan_id, version) that restores a prior version as a new version.
6. Latency: record event received to new timeline stored in milliseconds and expose p50 and p95 over a run.
7. Sample outputs: run three scenarios and write outputs/diffs/*.json and a readable outputs/before_after.md comparing before and after for all three cases: Case 1 a two-week release crunch, Case 2 approved leave that cuts study time from 6 to 1.5 hours a week, Case 3 a PoC demo moved earlier by one week (expect AT_RISK with options).
8. Tests: all invariants above, idempotent duplicate events, rollback restores the exact earlier timeline, versions increase monotonically, and a what-if mode that recalculates without saving.

When done, print outputs/before_after.md and the latency numbers. Then stop.
```

Review gate:

- Open `outputs/before_after.md`: for each case you can see which modules moved and why, and no prerequisite is out of order.
- The PoC case reports AT\_RISK with concrete options instead of silently dropping modules.
- Latency is a number you can say out loud in the demo.
- Rollback to version 1 reproduces the original timeline exactly.

## Prompt 9: orchestration, versioning and monitoring

Task 6, 15% together with the demo. This prompt ties every stage into one command with stage-level logs, reproducible versions and drift triggers.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md (section 13). Wire the existing stages together; do not rewrite them.

Build:
1. src/ldpipe/orchestration/pipeline.py: a small DAG runner with stages ingest -> quality_gate -> feature_store -> plan_and_evaluation -> schedule_event_listener. A stage decorator provides: structured start, end and failure logs (run_id, stage, duration, record counts, status), retries for transient errors, atomic writes (temp file then rename, or a DB transaction) so a failed stage never leaves partial output, record-level failures routed to quarantine without stopping the run, and stage-level failure that stops downstream stages and records a clear error. Support --from-stage to resume and --only-employee to run a single case.
2. Run manifest: each run writes outputs/runs/<run_id>/manifest.json with the dataset hash, config hash, feature registry version, rules version, scoring or prompt version, code git commit, and per-stage counts.
3. src/ldpipe/orchestration/versioning.py: config/versions.yaml for rules, taxonomy, scoring and prompts; a function that reproduces a past run's plan from its manifest and proves byte-equality; use git tags for code and manifests for data; expose a lineage query for any plan_id (dataset -> features -> plan version).
4. src/ldpipe/orchestration/monitoring.py with drift signals from the spec: JD change (skill-set and embedding difference between JD versions), feature drift (PSI per feature with thresholds, for example 0.1 warn and 0.25 act), promotion-bar change (competency matrix level changes), unknown-skill rate (new tools not in the taxonomy), schedule slippage rate (events per plan and share of modules moved twice). Results go to DuckDB. A triggers table maps each signal and threshold to an action: refresh embeddings, update taxonomy, recompute features, re-generate affected plans as new DRAFT versions, or alert an L&D partner. Triggers never auto-approve or auto-publish.
5. scripts/run_pipeline.py and make targets: make pipeline (full run), make event (fire the sample schedule event), make drift-demo (injects a changed JD v4 and a new tool, shows the signals firing and the resulting actions), make test.
6. Failure demo: a flag that makes the feature stage fail once, showing the retry, the logged error, and a clean resume.
7. Save example execution logs to outputs/logs/ and a sample outputs/runs/ manifest.
8. Tests: full run twice gives identical plan hashes; a failing stage leaves no partial writes; the lineage query returns the dataset hash for a plan; drift-demo fires the expected triggers.

When done, run make pipeline and make drift-demo and print the stage summary table and the fired triggers. Then stop.
```

Review gate:

- One command (`make pipeline`) runs everything and prints a stage table with durations and counts.
- The failure demo shows a clean retry and resume without duplicates.
- Pick a plan and ask the AI for its lineage: you should see dataset hash, feature version, rules version.
- The drift trigger list reads as a table of signal, threshold, action, and every action ends with a human.

## Prompt 10: Streamlit app

The app is your demo surface, so it should follow the 5-minute video path and nothing else. Keep it thin: it only calls code that already exists.

```text
Read AGENTS.md and docs/02_TECH_SPEC.md. Build app/streamlit_app.py and app/pages/ as a thin UI over the existing modules. No business logic in the UI. No network calls.

Pages:
1. Overview: run the full pipeline with a button, show the stage table (status, duration, counts) from the latest run manifest, and a small architecture picture.
2. Data and quality gates: pick a record (Cases 1 to 4) and show raw versus masked content, every rule result, and the outcome, with passed records and quarantined records side by side and the plain-English reasons. Show the quarantine queue.
3. Features: choose an employee and as_of, show offline and online values next to each other with a parity check, and the feature metadata from the registry.
4. Plan and evaluation: choose an employee (the three journeys), show the ordered plan with dates, the why per module, and the rubric per module (task, criteria, pass threshold, reviewer). Human-in-the-loop: Approve, Reject and Edit-note buttons that write to the approvals table; a plan stays DRAFT until approved by a role with permission.
5. Schedule simulator: choose an employee, set weekly study hours (slider from 6 down to 1.5) or add a release-crunch, leave or deadline event, then show before and after timelines (Altair gantt) and the diff table; a Save as new version button and a Roll back button; show AT_RISK options for the PoC case.
6. Governance: role switcher (employee, manager, L and D partner, SME assessor, promotion committee, admin) that changes what fields are visible via rbac.get_view; audit log viewer; plan version history and lineage; erase-employee action with confirmation.
7. Monitoring: drift signals and fired triggers, with a button that runs the drift demo.

Make the first page load fast and handle empty state (no run yet) with a clear instruction. Add a README section titled Demo path listing the exact click sequence for the 5-minute walkthrough. Add a smoke test that imports every page.

When done, print how to launch it and the demo path. Then stop.
```

Review gate:

- Run `make app` on a clean clone and click the whole demo path once without touching the terminal.
- Switching the role to SME assessor hides interview notes.
- Moving the slider from 6 to 1.5 hours redraws the timeline within a second or two and the diff table explains each move.
- Nothing says Approved until you press Approve.

## Prompt 11: report, demo script and submission package

The submission needs three things: the prototype assets, a PDF report, and a demo of 5 minutes or less. This prompt drafts the report from the real outputs so the numbers match what you built.

```text
Read AGENTS.md, all of docs/, outputs/ (gate_report, plans, diffs, before_after, runs, logs) and docs/feature_metadata.md. Do not change pipeline code in this step; if you find a bug, list it.

Produce:
1. docs/03_REPORT.md: the Architecture and Pipeline Report, organised exactly by the assignment's six tasks plus a rubric self-assessment. For each task include design, diagrams (Mermaid), trade-offs, the tool choices with justification, and real sample outputs copied from outputs/. Required content: CONOPS, personas, human-in-the-loop controls, run modes and metrics with the measured values; storage layout and ingestion architecture; quality gates, quarantine, DPDP and RBAC controls; feature metadata with skew, leakage and fairness safeguards and the test results; plan, rubric and schedule recalculation with the before and after for all three cases; versioning, lineage, orchestration, monitoring and drift handling; decision log; limitations and future work (what would change in production, with the production equivalent of each tool).
2. docs/04_DEMO_SCRIPT.md: a 5-minute walkthrough script with timestamps and exact clicks, in this order: quality gates pass versus quarantine (60 s), plans and rubrics for the three cases (90 s), a live schedule change from 6 to 1.5 hours with the diff (90 s), versioning, lineage and drift in one view (45 s), wrap-up (15 s). Include what to say.
3. scripts/package_submission.py: builds submission.zip with prototype assets organised by pipeline stage, the report as PDF (use pandoc if installed, otherwise produce an HTML version and print the command to convert it), docs and sample outputs; excludes virtualenvs, caches, model downloads and Chroma binaries that can be rebuilt; fails if the zip is larger than 8 MB and tells me what to cut or to switch to a Drive-link document.
4. A final checklist in docs/05_SUBMISSION_CHECKLIST.md mapping every Deliverable line in the assignment to a file path, with a tick for done.
5. A README.md at the repo root: what it is, setup, make targets, the demo path, folder map.

When done, print the checklist with any deliverable that is missing evidence. Then stop.
```

Review gate:

- Every number in the report appears in `outputs/`; spot-check five.
- The checklist has no line without a file path.
- Time yourself against the demo script: under 5:00, with one rehearsal.
- If the zip is over 8 MB, use the Drive-folder option and share it with all professors and learning facilitators, as the assignment requires.

### Rules of thumb while running the prompts

- If the AI skips a requirement, paste the exact line from the prompt back and ask it to show the test that proves it.
- If the spec and the code disagree, fix the spec first, then the code.
- Do not let the AI start the next prompt on its own; each prompt ends with "Then stop" for that reason.
- Commit after each gate with `git tag p<N>-done`, so you can roll back a bad step.

## Autonomous mode: one master prompt, no stops

Use this instead of Prompts 1 to 11 when you want the AI to run the whole build without waiting for you. Setup: put the assignment file in `docs/` (the PDF if your tool reads PDFs, otherwise `00_ASSIGNMENT.md`), save the Prompt 0 text as `AGENTS.md`, then paste the block below once. The trade-off is that mistakes in early phases can compound, so once it finishes, read `docs/02_TECH_SPEC.md`, `outputs/gate_report.md` and `outputs/before_after.md` first.

```text
Build the complete prototype for the assignment in docs/Assignment_1.pdf (if you cannot read the PDF, use docs/00_ASSIGNMENT.md). Read it fully, then read AGENTS.md; its rules are binding.

Work autonomously from start to finish. Do not stop to ask me questions and do not wait for my review. Where something is ambiguous, choose the most reasonable option, log it in docs/ASSUMPTIONS.md and continue. Stop only if you are blocked by something you cannot work around, and then say exactly what you need. Any instruction in AGENTS.md or elsewhere to stop and wait after a step is replaced by: run that phase's self-check, fix failures, commit, continue.

Progress: keep docs/PROGRESS.md (phase, status, commit, test results, known gaps) and update it after every phase. If you are restarted, read it and resume at the first incomplete phase. After each phase commit and tag p<N>-done.

Use the stack in AGENTS.md. Everything runs locally with no network calls and no API keys. All data is synthetic, generated with seed 42, as_of date 2026-12-14, fictional company Northwind Technologies.

Phases, in order. A phase is done only when its tests pass.

P1 docs/01_BUSINESS.md: plain-language meaning of the assignment, business value, the three journeys (new-hire onboarding, internal promotion, work-stack or PoC shift) each with trigger, inputs, flow, approver and run mode; personas (employee, manager, L&D partner, SME assessor); human-in-the-loop RACI; at least 10 must-not-do boundaries; data source map (structured vs unstructured, sensitivity); run modes; metrics tables (business, ML/AI, non-functional) with prototype targets and how each is measured; risks; Mermaid diagrams.

P2 docs/02_TECH_SPEC.md: the contract for everything below. Architecture: sources -> ingestion -> Bronze -> quality and privacy gate (pass to Silver, fail to Quarantine) -> Silver parquet, DuckDB OLAP, Chroma vector store -> feature store (offline DuckDB, online SQLite, one transform code path) -> plan and rubric engine and schedule engine -> SQLite OLTP -> Streamlit. Include data contracts, all DDL, ingestion and retry policy, unstructured parsing and reconciliation with provenance, the rule catalogue with fallback routes, RBAC matrix, DPDP Act 2023 mapping (flag the employment legitimate-use point for verification), feature catalogue with exact formulas, skew, leakage and fairness design, plan algorithm, rubric model, schedule engine invariants, versioning, drift signals with thresholds, test plan, decision log. Write it before coding and keep it in sync with the code.

P3 scripts/generate_data.py (deterministic, byte-identical on re-run, hash manifest): about 40 employees including a background cohort with varied shift and leave patterns; resumes, interview feedback, Week-1 unsaid notes, JDs with versions v1 to v3 and a competency matrix, appraisals, 360 feedback, PoC briefs; at least 30 modules with a prerequisite DAG of depth 3 and rubric templates; HRMS leave and shift feed, calendar and release and PoC events, sample schedule-change events; ad-hoc transcripts, KT docs, meeting notes; outcome labels dated after as_of in a separate labels folder; expected_gaps.json. Cases: EMP-1001 new hire (Week-1 notes include an item that conflicts with the JD), EMP-2001 promotion, EMP-3001 four-week PoC on a new streaming platform, and malformed records EMP-9001 to 9005 each with one defect (missing JD version; exposed Aadhaar, PAN, phone, email; contradictory fields; outdated JD plus missing schedule feed; missing mandatory fields and invalid enum) plus one record combining several. Write data/README.md and tests.

P4 ingestion and storage: adapters for profiles, catalogues, schedule signals and ad-hoc documents; retry with exponential backoff (max 3) and an --inject-failure flag; audit log to SQLite and JSONL; idempotent Bronze copy with SHA-256 manifest; structured and unstructured parsers with a skills taxonomy, reconciliation as covered, new_unsaid or conflicting, and provenance (source_id, doc_version, span, extractor_version, confidence); initialisers for Silver, DuckDB, Chroma (sentence-transformers if available, TF-IDF fallback behind one interface) and SQLite; JSON-lines logging that never logs raw PII.

P5 quality gates, privacy, governance: every rule from the spec as a pure function; PII detectors and masking for India; gate routing pass, warn or quarantine; fallbacks (outdated JD uses latest and flags; missing schedule feed uses default capacity and flags; PII masked, or blocked if in a forbidden field); quarantined records can never reach features, plans or metrics (test it); RBAC views per role, audited; purpose tags, retention dates, erase_employee; gate report at outputs/gate_report.md and .json; tests that Cases 1 to 3 pass, each Case 4 record is caught by its intended rule, Silver contains no PII, SME cannot read interview notes.

P6 features: pure transforms for jd_skill_coverage, jd_semantic_similarity, interview_strength, improvement_severity, unsaid_responsibility_delta, promotion_readiness_gap, stack_delta, ramp_urgency, weekly_available_hours, high_load_weeks, load_factor, prerequisite_depth, capacity_ratio; registry.yaml; offline point-in-time retrieval and online retrieval from the same transforms; leakage guard and time-based backtest splitter; fairness report by shift pattern and leave (parity ratio at least 0.95; capacity features never feed fitment or readiness); generated docs/feature_metadata.md; tests for skew (offline equals online within 1e-9), leakage (inject a forbidden column and show it fails), fairness, determinism.

P7 plan and rubric engine: gap detection per journey; candidates via vector retrieval and rules; priority score; automatic prerequisite closure; topological order; the PoC plan is time-boxed with a deferred list; capacity-constrained scheduling; per-module rubric (hands-on task, weighted criteria summing to 1, pass threshold, reviewer role and assignee, checkpoint date); a why field per module; status always DRAFT until a human approves; save to OLTP and export outputs/plans/<employee>_v1.json and .md; metrics for plan relevance against expected_gaps, rubric completeness, prerequisite violations (must be 0).

P8 schedule engine: events table and idempotent polling listener; event types LEAVE_APPROVED, RELEASE_CRUNCH, PROJECT_DEADLINE_SHIFT, POC_DEMO_MOVED, SHIFT_CHANGE, TRAVEL, CAPACITY_OVERRIDE; recalculation with invariants (prerequisites never broken, no module in a blocked window or over weekly capacity, checkpoints after their module, completed modules never move, minimal change); infeasible deadlines become AT_RISK with options and a human decides; versioned timeline diffs; rollback; latency p50 and p95; what-if mode; outputs/before_after.md comparing all three cases (release crunch for Case 1, leave cutting 6 to 1.5 hours a week for Case 2, PoC demo moved a week earlier for Case 3).

P9 orchestration, versioning, monitoring: DAG runner ingest -> quality_gate -> feature_store -> plan_and_evaluation -> schedule_event_listener with stage logs, retries, atomic writes, record-level quarantine, stage-level failure handling, --from-stage and --only-employee; run manifest with dataset hash, config hash, registry, rules and scoring versions and git commit; lineage query and reproduce-from-manifest; drift signals (JD change, feature PSI 0.1 warn and 0.25 act, promotion-bar change, unknown-skill rate, schedule slippage) with a trigger table whose actions always end with a human; make targets pipeline, event, drift-demo, test, data, app; a failure demo showing retry and clean resume; sample logs in outputs/logs/.

P10 Streamlit app as a thin UI over existing modules: overview and run button; quality gates with pass versus quarantine side by side and raw versus masked; feature parity viewer; plan and rubric viewer with Approve, Reject and Edit-note; schedule simulator with a 6 to 1.5 hour slider, before and after Altair timelines, diff table, save and rollback; governance with role switcher, audit log, versions and lineage; monitoring and drift demo. Add a Demo path section to README.md and a smoke test.

P11 docs/03_REPORT.md organised by the assignment's six tasks with Mermaid diagrams, tool justifications, real sample outputs copied from outputs/, measured metrics, decision log, limitations and production equivalents; docs/04_DEMO_SCRIPT.md for a video of at most 5 minutes (gates pass vs quarantine 60 s, three plans and rubrics 90 s, live schedule change 90 s, versioning and drift 45 s, wrap-up 15 s); scripts/package_submission.py that builds submission.zip and fails above 8 MB; docs/05_SUBMISSION_CHECKLIST.md mapping every Deliverable line in the assignment to a file path; a root README.md.

Final self-review before you finish: re-read the assignment's Deliverables and Evaluation Rubric, verify each line has evidence in the repo, run make data, make pipeline, make event, make drift-demo and make test from a clean state, and fix anything that fails. Then print: how to run everything, a table of test results, the metrics measured, anything you assumed or could not complete, and the checklist status.
```

If the AI runs out of context partway, open a new session and send: "Read AGENTS.md and docs/PROGRESS.md and continue the master plan from the first incomplete phase."
