# Assignment 1 — Architecting AI Systems

Architecting AI Systems – Assignment I

Submission Date: Refer to the assignment announcement

Weightage: EC1 - 10

Title: End-to-End Data & Feature Pipeline for an AI-Enabled L&D Competency, Onboarding & Career Progression System

Objective

Design and demonstrate an end-to-end data architecture, feature pipeline, and working prototype for an enterprise Learning & Development (L&D) system. The design and demonstration must support multi-source ingestion, quality validation gates, feature engineering with skew and leakage prevention, customised learning plan and evaluation-rubric generation, dynamic schedule recalculation, versioning, and governance—aligned with modern AI systems architecture practices. Students are free to choose their own tools, platforms, and prototyping approaches.

Business Context

Enterprise Learning & Development (L&D) teams often rely on static, generic training catalogues that fail to match actual day-to-day job demands. Your internal client—the Enterprise L&D & Talent Platform Team—wants to build an intelligent Competency Development, Onboarding & Career Progression System that tailors learning to three real employee transitions:

New-Hire Onboarding: Assessing a new joiner using their resume, interview feedback (positives and areas of improvement), the official Job Description (JD), and practical "unsaid" expectations that emerge during the first week on the job (such as undocumented team handoffs, legacy tool quirks, and informal stakeholder expectations).

Internal Promotion & Role Growth: Assessing an existing employee targeting a promotion or higher-scope role using the target role's JD and competency matrix, past appraisals, project delivery history, and 360-degree or mentor feedback.

Work-Stack & Assignment Shifts (Temporary Assignments, Short Projects & PoCs): Assessing an employee whose day-to-day tech stack or scope changes temporarily—such as joining a short project, taking a secondment or temporary assignment, or building a Proof of Concept (PoC) on a new platform, cloud service, or framework—so they can ramp up quickly without delivery delays.

Once a personalised training plan is generated for any of these tracks, the system must also define objective post-training evaluation criteria (practical tasks or demos, rubric scores, reviewer sign-off) and automatically adjust training timelines when the employee's work schedule changes (such as a release crunch, quarter-end close, shift duties, client travel, PoC deadlines, or approved leave).

Solution Scenario

As an AI Systems Architect & Data Platform Designer working with the L&D Platform Team, you are tasked with designing and demonstrating a modular, governed pipeline supporting batch (pre-joining preparation, periodic promotion sweeps), online or on-demand (plan creation after Week-1 check-ins, promotion nominations, or PoC or assignment tagging), and event-driven (real-time schedule recalculation) execution. Your design and demonstration must ensure that recommendations and timelines are accurate, fair, auditable, and free from data leakage or training-serving skew.

Tasks and Deliverables

1. Concept of Operations (CONOPS) & Problem Framing

Define the CONOPS across all three employee journeys (New-Hire Onboarding, Internal Promotion, and Work-Stack / Assignment / PoC Shifts): user personas (employee, reporting or hiring or PoC manager, L&D partner, SME assessor), human–AI interaction posture (AI recommends and drafts; humans review and approve—never auto-approving promotions or failing probation), operational constraints, and explicit "must-not-do" boundaries.

Map all data sources across structured (JDs, skill matrices, HRMS leave and shift logs, sprint or PoC calendars) and unstructured or semi-structured inputs (resumes, interview feedback, Week-1 unsaid expectation notes, appraisal and 360 notes, PoC briefs).

Specify measurable business, ML/AI, and non-functional (NFR) metrics (plan relevance, rubric clarity, schedule-update latency, skill lift after training, fairness parity across shifts and leave, and auditability).

Deliverables:

Architecture & CONOPS section in the report covering system boundaries, stakeholder flows, run modes (batch vs. on-demand vs. event-driven), and success metrics.

2. Data Ingestion & Multi-Layer Storage Architecture

Design ingestion flows for at least three distinct data categories:

Employee and role profiles (resumes, JDs, interview, appraisal, and 360 feedback, Week-1 unsaid notes, PoC or assignment briefs).

Learning and rubric catalogues (training modules, prerequisites, post-training evaluation templates).

Schedule and workload signals (HRMS leave and shift feeds, calendar availability, sprint, release, or PoC milestone events).

Adhoc documents – Transcripts, KT documents, meeting notes

Design a multi-layer storage layout separating Raw (Bronze), Cleansed/Structured (Silver), Analytical Warehouse (OLAP), Vector/Document Store (for JDs, rubrics, and PoC guides), and Low-Latency Operational Store (OLTP) for active plans and timelines.

Explain how unstructured Week-1 unsaid expectations and short-notice PoC briefs or adhoc documents are parsed, reconciled against formal JDs /  current assignment, and stored with clear source provenance.

Deliverables:

Storage layout and ingestion architecture diagram and specification in the report.

Ingestion flow definitions or prototype assets showing error handling, retries, and structured audit logs using whichever tools you choose.

3. Data Profiling, Quality Gates & Privacy Scrubbing

Define automated validation checks before data enters the feature pipeline:

Schema validation, missing mandatory fields, outdated JD or rubric versions, sharp conflicts in feedback, missing schedule feeds, and PII or sensitive data detection and masking.

Quarantine and fallback routing when a record fails validation so bad inputs do not corrupt plans or metrics.

Address privacy, RBAC, and compliance aligned with India's DPDP Act and enterprise HR governance (restricting visibility of interview notes, promotion committee inputs, and calendar details by role).

Deliverables:

Validation and quality-gate logic or prototype demonstrating pass vs. quarantine handling on sample valid and malformed records.

Data Quality & Governance summary in the report.

4. Feature Engineering & Unified Feature Store

Engineer features across all three tracks using shared transformation logic:

Fitment & Gap Features: Resume or work-history match to the JD, interview or appraisal strength and improvement severity, Week-1 unsaid responsibility delta, promotion readiness gap, and work-stack or PoC delta (current stack vs. target tool or platform and ramp-up urgency).

Schedule & Capacity Features: Weekly available learning hours, upcoming high-load windows (releases, audits, travel, PoC demos), and module prerequisite order.

Demonstrate how training-serving skew, data leakage (such as using future promotion or PoC outcomes or post-training scores during offline training or backtesting), and fairness bias (such as penalising staff on rotational shifts or approved leave) are prevented.

Design or implement a feature store or metadata registry using tools of your choice supporting consistent offline and online retrieval.

Deliverables:

Feature logic or prototype and unified feature store setup.

Feature metadata documentation (names, sources, formulas, skew and leakage safeguards) in the report.

5. Customised Plan, Evaluation Criteria & Dynamic Schedule Engine

Build the decision or generation logic (using rules, scoring models, embeddings, retrieval, or workflows in your chosen stack) that produces:

An ordered, prerequisite-aware customised training plan for Onboarding, Promotion, and Work-Stack or PoC Shift cases.

Post-training evaluation criteria attached to each module (hands-on task or PoC demo deliverable, rubric pass threshold, and designated SME or manager reviewer).

Implement an event-driven schedule recalculation flow that ingests a work-schedule change event (such as a two-week release crunch, PoC deadline shift, or leave reducing study bandwidth from 6 hours/week to 1.5 hours/week), shifts module dates and evaluation checkpoints without breaking prerequisites, and records a versioned timeline diff.

Deliverables:

Plan generation, evaluation rubric mapping, and event-driven timeline recalculation prototype or flow.

Sample generated outputs comparing all three employee cases before and after a schedule disruption.

6. Versioning, Observability & Pipeline Orchestration

Version datasets, feature definitions, scoring rules or prompts, and generated plans using tools of your choice for full reproducibility and rollback.

Automate the end-to-end workflow (Ingestion → Quality Gates → Feature Store → Plan & Evaluation Generation → Schedule Event Listener) with stage-level logging and failure handling.

Define monitoring and continual-learning triggers for data or concept drift (such as evolving JDs, changing promotion bars, new tech stacks or PoCs, or recurring schedule slippage).

Deliverables:

Orchestration workflow or prototype and execution logs showing end-to-end runs.

Versioning, monitoring, and drift-handling design in the report.

Additional Instructions & Submission Requirements

Use a realistic synthetic dataset covering at least:

Case 1: A new hire (resume, interview positives and gaps, JD, and Week-1 unsaid responsibilities).

Case 2: An internal promotion candidate (current vs. target JD, past appraisals, and 360 feedback).

Case 3: An employee assigned to a temporary project, secondment, or new-platform PoC (current stack, PoC or assignment brief, target platform, and tight delivery window).

Case 4: An intentionally malformed or incomplete record (such as missing JD version, exposed PII, or contradictory fields) to prove quality gates work.

You are free to use any tools, frameworks, no-code/low-code workflows, notebooks, scripts, or platforms that best fit your design—just document your tool choices and justify why you selected them.

Submission Format: A single archive or bundle (max of 8MB or otherwise a document with links to a google drive folder with all relevant access to the evaluation team including all the professors and learning facilitators for this subject ) containing:

Prototype / Workflow Assets: Organised clearly by pipeline stage using whatever tools or formats you choose.

Architecture & Pipeline Report (PDF): Complete design, diagrams, trade-offs, governance and DPDP controls, and sample outputs.

Demo Walkthrough (<=5 mins video or live demonstration): Showing quality gates (pass vs. quarantine), plan and evaluation criteria generation across all three cases, and a live work-schedule change recalculating timelines.

Evaluation Rubric (10)

Component

Description

Weight

Problem Formulation & CONOPS

Clear framing across onboarding, promotion, and work-stack or PoC shifts; well-defined personas, human-in-the-loop controls, run modes, and metrics.

15%

Data Pipeline & Quality Gates

Multi-layer storage design (OLTP, OLAP, Vector), robust ingestion, automated validation and quarantine gates, and privacy or DPDP controls.

30%

Feature Store & Skew/Leakage Prevention

Unified offline and online feature logic covering skill gaps, stack deltas, and schedule capacity; clear safeguards against skew, leakage, and bias.

20%

Plan, Evaluation & Schedule Engine

Working prototype generating prerequisite-ordered plans, clear post-training evaluation rubrics, and accurate event-driven timeline updates.

20%

Versioning, Orchestration & Demo

Reproducible lineage and orchestration, drift monitoring design, clear tool justification, and a smooth end-to-end walkthrough.

15%
