# ldpipe — Northwind L&D prototype

A local, synthetic-data prototype for onboarding, promotion development, and short PoC learning plans. The pipeline validates and masks input, computes shared features, drafts prerequisite-aware plans with evaluation rubrics, and recalculates schedules when availability changes. Human reviewers own every approval.

## Setup and commands

```bash
make setup
source .venv/bin/activate
make data
make pipeline
make test
```

Useful demo commands: `make event` queues the sample leave/capacity change; `make drift-demo` injects synthetic JD/tool drift. The app runs locally at the Streamlit URL printed by the command.

To use the cross-links between both interfaces, launch each command in its own terminal. They run as separate local servers and read the same project data, Silver records, plan files, and SQLite store. Stop each server with `Ctrl+C`:

```bash
make portal  # employee and manager Learning Hub
make app     # Prompt 10 technical review console
```

## Learning Hub

Run `make portal` for the separate employee and manager experience. **My learning** shows a person's plan, learning steps, evaluation details, timeline, and how the focus areas were derived. **Team learning** shows a manager's direct reports and review queue. Before approval, managers confirm the employee context and source records, the evidence behind skill focus areas, and the module matches, prerequisites, schedule, and rubrics. They can request changes with a note, then preview or save capacity, absence, delivery-crunch, or travel changes through the existing event pipeline. The sidebar identity switcher is for synthetic demo personas; it is not an authentication system. The Prompt 10 technical review console remains available with `make app` and links to the same data through **People and catalogue**.

### Learning Hub walkthrough

1. If no plans exist yet, run `make data` and `make pipeline` once.
2. Launch `make portal`, choose **My learning**, and select a journey profile such as Aarav Mehta.
3. Read the plan status first. A draft is waiting for manager review; approved plans are ready to follow. Open a learning step to see its practice task and review criteria.
4. Switch to **Team learning** and choose the matching demo manager: MGR-001 for Aarav, MGR-002 for Ananya, or MGR-003 for Vihaan.
5. Review the employee’s plan. Approve it, or add a note before requesting changes. Switch back to **My learning** to see the updated status and any manager note.
6. In the manager view, open **How this plan was built** and review the source evidence, focus-area rationale, direct module matches, prerequisites, and rubrics. Approve the draft or request changes with a note.
7. Preview a capacity change or a leave/absence, delivery-crunch, or travel block. Review the proposed timeline and diff; **Save schedule update** creates a new version and returns the plan to draft review.

Use **People and catalogue** in the review console to inspect the shared synthetic roster, gated Silver snapshot, PII-masked raw-source previews, taxonomy, preloaded modules, derived gaps, and plan-to-source lineage. That page is read-only; create/update/delete workflows are not implemented yet.

The prototype covers plan recommendations, manager review, and schedule changes. It does not host course content or record learner evidence/completion.

## Demo path

1. **Overview (20 s):** click **Run full pipeline** and point to the stage status/duration/count table and architecture.
2. **Data and quality gates (60 s):** select **Case 1 · new hire**, show raw versus Silver plus passed rule results; select **Case 4 · PII fixture**, show the masked values and warning; then show a quarantined malformed case and its plain-English reason.
3. **Features (35 s):** select EMP-1001 at `2026-12-14`; compare offline and online columns and the parity indicator.
4. **Plan and evaluation (55 s):** inspect EMP-1001’s module `why` and rubric; switch to EMP-2001 and EMP-3001 to show the distinct journeys. Select **manager**, enter a reviewer ID, then press **Approve plan** to demonstrate the human-only action.
5. **Schedule simulator (70 s):** select EMP-2001, choose **LEAVE_APPROVED**, move weekly study hours from 6 to 1.5, and inspect the before/after timelines and diff. Click **Save as new version** only after reviewing the change. Select EMP-3001 and choose **POC_DEMO_MOVED** to show its `AT_RISK` options.
6. **Governance (25 s):** switch to **SME assessor** and show restricted interview/committee fields; show lineage/version history and audit entries.
7. **Monitoring (35 s):** click **Run drift demo** and show the drift signals and human-ended actions.

Approximate total: 5 minutes. Generated data is fictional. The app makes no network calls.
