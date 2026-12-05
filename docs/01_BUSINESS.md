# Business Brief — Northwind Technologies L&D System

## 1. What this assignment means in plain language

Northwind Technologies, an India-based company of about 2,000 people, wants to replace generic training suggestions with learning plans tied to the work employees actually need to do. The prototype brings together role, feedback, learning catalogue and schedule information; checks quality and privacy; and recommends a prerequisite-ordered plan with a practical evaluation rubric. It supports new hires, people preparing for a higher-scope role, and employees moving onto a temporary assignment or new technology stack. When availability changes, it recalculates dates and records what moved. The system drafts recommendations only: a permitted human reviews and approves plans and consequential talent decisions. Success means the team can demonstrate the full, auditable path using synthetic data, including a malformed record safely routed away from planning.

## 2. Business problem and value

Generic catalogues describe available courses, but do not show which skills a person needs for a particular job, project, or near-term delivery. Managers and L&D partners must manually reconcile JDs, feedback, informal team knowledge, course prerequisites, and changing calendars. This can lead to irrelevant training, repeated manual coordination, delayed ramp-up, inconsistent evaluation, and schedules that become stale after leave or delivery events. These are problem areas to measure in the prototype, not asserted company baselines.

The Enterprise L&D and Talent Platform Team wants one governed workflow that turns current, permitted evidence into explainable learning recommendations, attaches objective hands-on rubrics, and adjusts dates when work capacity changes. Northwind receives a reproducible decision trail; employees and reviewers retain control over consequential decisions.

## 3. Scope

| In scope | Out of scope | Assumptions |
|---|---|---|
| Three employee journeys; profile, role, catalogue and schedule inputs; document parsing and provenance; quality, privacy and quarantine gates; shared features; plans, rubrics and schedule diffs; human review; versioning, monitoring and a local demo. | Production HR integration; automatic hiring, promotion, probation or performance decisions; automatic plan approval; real employee data; network-dependent AI; claims of legal compliance or validated predictive accuracy. | All prototype data is synthetic. Northwind is fictional. India’s DPDP Act 2023 is a design consideration; legal interpretation is outside the prototype and must be checked against course material or counsel. A missing or unreliable schedule feed uses an explicit flagged fallback, not an inferred personal penalty. |

## 4. Employee journeys

### New-Hire Onboarding

| Item | Description |
|---|---|
| Trigger / run mode | Joining date enters the pre-joining batch; a Week-1 check-in can trigger an on-demand refresh. |
| Inputs | Resume, interview feedback, official JD and competency expectations, Week-1 notes about undocumented responsibilities, module catalogue, schedule availability. |
| Current pain | Generic onboarding misses role-specific gaps and informal handoffs; feedback and team knowledge are scattered. |
| Future flow | 1. Load synthetic profile and JD. 2. Validate versions and required fields. 3. Mask personal identifiers and quarantine invalid records. 4. Reconcile Week-1 expectations with formal responsibilities. 5. Calculate point-in-time skill and capacity features. 6. Recommend prerequisite-ordered modules. 7. Attach practical rubrics and explain each recommendation. 8. Route the draft to the manager/L&D reviewer. |
| Outputs / approver | Draft plan, reasons, rubrics and timeline; hiring or reporting manager approves the plan, with L&D review as needed. Probation outcomes remain human decisions. |

### Internal Promotion

| Item | Description |
|---|---|
| Trigger / run mode | Manager or employee requests a target-role review on demand; periodic promotion sweeps may run in batch. |
| Inputs | Current and target JDs, target competency matrix, appraisals, project delivery history, 360 or mentor feedback, learning catalogue and availability. |
| Current pain | Evidence is spread across systems and reviewers may apply role expectations inconsistently. |
| Future flow | 1. Record the target role and its version. 2. Check required evidence and conflicts. 3. Enforce role-based access to sensitive feedback. 4. Compare point-in-time evidence with target competencies. 5. Identify explainable development gaps. 6. Recommend learning modules and practical evidence tasks. 7. Attach rubric and reviewer role. 8. Present a draft for authorized human review. |
| Outputs / approver | Draft development plan and competency evidence summary; authorized manager and promotion committee handle nomination and decision separately. The system never decides promotion readiness as an employment outcome. |

### Work-Stack / Assignment / PoC Shift

| Item | Description |
|---|---|
| Trigger / run mode | A PoC or assignment brief is tagged on demand; subsequent schedule changes run event-driven. |
| Inputs | Current stack and work history, assignment/PoC brief, target platform, deadline or demo date, module prerequisites, calendar and workload signals. |
| Current pain | Short projects start quickly, while learning plans can be too broad or ignore delivery windows. |
| Future flow | 1. Register assignment, target tools and deadline. 2. Validate brief and schedule feeds. 3. Extract skills and responsibilities with source spans. 4. Compare target needs with current skills. 5. Prioritize a time-boxed, prerequisite-aware plan. 6. Attach a PoC/demo rubric and reviewer. 7. Recalculate when leave, release crunch or deadline events arrive. 8. Show the versioned diff and options to a human. |
| Outputs / approver | Draft time-boxed plan, deferred modules, evaluation rubric and updated timeline; manager/L&D reviewer accepts the plan or schedule change. Infeasible dates are marked at risk with options. |

## 5. Personas

| Persona | Goals and pains | What they see | What they approve | Must not see |
|---|---|---|---|---|
| Employee | Build relevant skills without disrupting work; wants understandable reasons and control over their plan. | Own plan, relevant masked evidence, dates, rubrics, status and permitted feedback. | Acknowledges or requests edits; does not approve own plan. | Other employees’ records, confidential committee inputs, unrelated calendar details. |
| Reporting, hiring or PoC manager | Ramp a person safely and meet delivery goals; lacks a unified view of skill needs and capacity. | Assigned employee’s plan, allowed evidence, workload windows and review trail. | Plan and schedule change within role permissions; provides evidence for talent processes. | Unrelated employees’ records, restricted interview or committee notes. |
| L&D partner | Ensure learning is relevant, feasible, consistent and measurable. | Authorized plans, catalogue mapping, rubric completeness, quality flags and aggregate metrics. | Plan/rubric review when assigned; escalates sensitive talent decisions. | Raw identifiers, unrestricted interview notes, private calendar content. |
| SME assessor | Assess practical skill evidence consistently. | Assigned rubric, task/demo evidence and relevant competency expectations. | Rubric result and reviewer sign-off for assigned assessment. | Interview notes, promotion committee inputs, unrelated appraisal details or private calendar events. |

## 6. Human–AI interaction and accountability

The system explains evidence, gaps, module choices and schedule changes, then saves recommendations as `DRAFT`. A human with permission can approve, reject or request edits. Promotion nominations, promotion outcomes and probation outcomes follow the organization’s human process and are never inferred as final decisions by this prototype.

R = Responsible for doing the work; A = Accountable decision owner; C = Consulted; I = Informed. Roles can vary by company policy; this prototype uses the following assignment.

| Decision | System | Employee | Manager | L&D partner | SME assessor | Promotion committee |
|---|---|---|---|---|---|---|
| Plan approval | R (draft only) | C | A/R | C | I | — |
| Rubric sign-off | R (draft only) | I | C | C | A/R | — |
| Promotion nomination | I | C | R | C | C | A |
| Probation outcome | I | C | A/R | C | C | — |
| Accepting a schedule change | R (recalculate and explain) | C | A/R | C | I | — |

## 7. Operational constraints and must-not-do boundaries

The prototype runs locally, uses deterministic synthetic data, and makes no runtime network calls or API-key-dependent requests. Raw PII may exist only in the synthetic Bronze input and is never logged; it is masked before Silver. Features use only evidence available as of the evaluation date. Shift pattern and approved leave may change available time, never skill score, relevance or readiness.

1. Never auto-approve a plan.
2. Never auto-approve or make a promotion nomination or decision.
3. Never fail probation or make a final probation decision.
4. Never expose interview notes to peers or unauthorized roles.
5. Never expose promotion committee inputs to unauthorized roles.
6. Never expose private calendar details when availability windows suffice.
7. Never penalize rotational/shift work or approved leave in fitment, relevance or readiness.
8. Never use promotion outcomes, post-training scores or future ratings as features.
9. Never allow quarantined records into features, plans or metrics.
10. Never write raw PII into logs, Silver, OLAP, vector content or UI views without permission.
11. Never break prerequisite order, exceed declared weekly capacity, or move a completed module during rescheduling.
12. Never silently drop a module when a deadline is infeasible; show at-risk status and human options.
13. Never use real personal data or send employee data to an external model or service.

## 8. Data source map

| Source | Form | Owner | Example | Update | Sensitivity | Journeys |
|---|---|---|---|---|---|---|
| Resume / work history | Unstructured | Employee / HR | Skills and experience | Joining or employee update | High | Onboarding, promotion, stack shift |
| Job description (current/target) | Structured and text | Hiring manager / HR | Responsibilities and required skills | On role change | Medium | All |
| Competency / skill matrix | Structured | HR / role owner | Skill level by competency | Role review | Medium | Onboarding, promotion, stack shift |
| Interview feedback | Unstructured | Hiring team | Strengths and improvement areas | Hiring | High | Onboarding |
| Week-1 expectations notes | Unstructured | Manager / team | Handoff or legacy-tool responsibility | Week 1 | High | Onboarding |
| Appraisals and delivery history | Semi-structured | Manager / HR | Dated feedback and project evidence | Review cycle | High | Promotion |
| 360 / mentor feedback | Unstructured | Reviewer / HR | Dated competency observations | Review cycle | High | Promotion |
| Assignment / PoC brief | Unstructured | Project / PoC manager | Target platform and demo deadline | Assignment start/change | Medium | Stack shift |
| Module catalogue and prerequisites | Structured | L&D | Module, duration, prerequisite IDs | Catalogue release | Low | All |
| Rubric / evaluation templates | Structured | L&D / SME | Task, criteria and pass threshold | Template release | Low | All |
| HRMS leave and shift feed | Structured | HRMS | Approved leave and shift windows | Daily or on change | High | All |
| Calendar availability | Structured / semi-structured | Employee / calendar system | Available time blocks, not event content | Daily | High | All |
| Sprint, release, audit and PoC milestones | Structured | Delivery / project team | Crunch window or demo date | On event/change | Medium | Stack shift; others when applicable |
| Transcripts, KT documents, meeting notes | Unstructured | Team / project owner | Tools, decisions and handoffs | As created | Medium to High | All as relevant |

## 9. Run modes

| Mode | Trigger and example | Expected prototype latency |
|---|---|---|
| Batch | Nightly or pre-joining run; prepare plans for next month’s joiners or refresh a promotion cohort. | Complete a 40-person synthetic cohort within 60 seconds on a typical laptop. |
| On-demand | Authorized user requests a plan after a Week-1 check-in, promotion review or PoC assignment tag. | One employee’s draft plan within 5 seconds after local data is available. |
| Event-driven | New leave, release-crunch, shift or deadline event; recalculate one active timeline and record a diff. | Persist a schedule diff within 2 seconds for a single synthetic plan. |

These are prototype targets for a small local dataset, not production SLAs.

## 10. Success metrics

All targets below are prototype targets on synthetic data. They are chosen to make the demo outcomes auditable and measurable; they do not claim validated real-world performance.

### Business

| Metric | Definition | Prototype target | Measurement on synthetic data | Owner |
|---|---|---:|---|---|
| Plan relevance | Relevant recommended modules / expected gap modules. | ≥ 0.80 | Compare generated modules with `expected_gaps` labels for Cases 1–3. | L&D partner |
| Rubric clarity | Required rubric fields present: task, weighted criteria, pass threshold, reviewer. | 100% of planned modules | Validate each generated rubric and count complete records. | SME assessor |
| Skill lift after training | Post-training score minus pre-training score for the same skill. | ≥ 0.10 on a 0–1 synthetic scale | Compare dated synthetic pre/post observations; outcomes excluded from features. | L&D partner |

### ML / AI

| Metric | Definition | Prototype target | Measurement on synthetic data | Owner |
|---|---|---:|---|---|
| Fairness parity by shift pattern | Ratio of plan relevance for rotational-shift group to regular-shift group. | 0.95–1.05 | Compare relevance with identical skill evidence and different shift labels. | L&D partner |
| Fairness parity by leave status | Ratio of plan relevance for approved-leave group to no-approved-leave group. | 0.95–1.05 | Compare relevance with identical skill evidence and different leave status. | L&D partner |
| Feature skew | Maximum absolute difference between offline and online values from shared transforms. | ≤ 1e-9 | Retrieve all registered features in both paths for each synthetic case. | Data engineer |
| Leakage | Count of forbidden future/outcome fields in feature inputs. | 0 | Inject forbidden fields and verify the feature guard rejects them. | Data engineer |

### Non-functional

| Metric | Definition | Prototype target | Measurement on synthetic data | Owner |
|---|---|---:|---|---|
| Schedule-update latency | Time from accepted event to persisted timeline diff. | p95 ≤ 2 seconds | Time repeated local event recalculations and report p50/p95. | Platform engineer |
| Auditability | Plans with dataset, feature, rules and scoring versions plus reviewer/action history. | 100% | Inspect plan metadata and audit log for every generated plan. | Platform engineer |
| Quality-gate catch rate | Malformed records routed to quarantine / intentionally malformed records. | 100% | Evaluate Case 4 fixtures against expected defects and reason codes. | Data engineer |
| PII leakage | Detected PII instances remaining in Silver, OLAP, vector content, UI or logs. | 0 | Scan generated stores, logs and role views using synthetic sentinel values. | Privacy owner |
| Batch runtime | Time to process the defined cohort. | ≤ 60 seconds for 40 records | Time a local full batch run. | Platform engineer |

## 11. Top risks and mitigations

| Risk | Mitigation |
|---|---|
| Poor or stale source data creates misleading plans. | Version inputs, validate required fields, flag fallbacks and quarantine blocking failures. |
| Sensitive feedback reaches the wrong viewer. | Role-based views, least privilege, audited access and masked storage. |
| Informal notes are interpreted incorrectly. | Preserve source spans and confidence; show extracted items for human review. |
| Schedule changes make plans infeasible. | Recompute against capacity and prerequisites; show AT_RISK options for human choice. |
| Shift or leave creates unfair recommendations. | Exclude capacity signals from fitment/readiness and compare relevance parity by groups. |
| Future outcomes leak into feature calculations. | Enforce point-in-time transforms and reject forbidden fields. |
| Offline and online calculations diverge. | Use one shared transform path and measure parity. |
| Prototype metrics are mistaken for production evidence. | Label targets and results as synthetic prototype measures; state limits in report/demo. |

## 12. Success criteria mapped to the assignment rubric

| Rubric component | Evidence of success |
|---|---|
| Problem Formulation & CONOPS (15%) | Three distinct journeys, defined personas, RACI, boundaries, run modes and measurable targets in this brief. |
| Data Pipeline & Quality Gates (30%) | Source map and a demonstrable Bronze → gate → Silver/quarantine path, with OLAP, vector and OLTP stores and privacy controls. |
| Feature Store & Skew/Leakage Prevention (20%) | Registered features use shared offline/online transforms; point-in-time, leakage and shift/leave fairness checks are evidenced. |
| Plan, Evaluation & Schedule Engine (20%) | Three ordered plans include complete rubrics; event recalculation preserves prerequisites and records a versioned before/after diff. |
| Versioning, Orchestration & Demo (15%) | One-command run, stage logs, reproducible lineage, drift triggers and a walkthrough under five minutes. |

## 13. Glossary

| Term | Meaning |
|---|---|
| Bronze / Silver | Immutable raw input layer / validated, typed and masked layer. |
| CONOPS | Concept of Operations: who uses the system, when and how. |
| Feature | A point-in-time value derived from permitted source evidence for planning. |
| Human-in-the-loop | A person reviews and owns consequential approvals and decisions. |
| JD | Job description for a role or assignment. |
| OLAP / OLTP | Analytical query store / operational store for active plans and events. |
| PoC | Proof of Concept: a time-limited demonstration of a proposed technology or approach. |
| Quarantine | Isolated records that fail blocking validation and cannot feed plans or metrics. |
| Rubric | Criteria and thresholds used by a named reviewer to assess practical evidence. |
| Training-serving skew | Difference between feature values used offline and those served online. |

### Assumptions made

- Prototype cohort size is 40 synthetic employees; performance targets apply to a typical laptop.
- The company’s role permissions and approval assignments in this brief are illustrative and must be adapted to course or organization policy.
- The synthetic `expected_gaps` labels and post-training observations are evaluation evidence only, never feature inputs.
- A 0–1 normalized scale is used where a numeric skill-lift or relevance score is needed.

### Open questions

1. Does the course require a particular interpretation or citation format for the DPDP Act’s employment-related provisions?
2. Should the team retain Northwind Technologies and the proposed numeric prototype targets?
